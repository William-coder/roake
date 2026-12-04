import asyncio
import json
import socket
import uuid
from itertools import count
from typing import Any, Dict, Optional, Set, TYPE_CHECKING

from ..core import protocol
from ..ros.ros_bridge import AmrRosBridge

if TYPE_CHECKING:
    from ..devices.arm_gateway import ArmGateway


class ClientSession:
    _ids = count(1)

    def __init__(
        self,
        writer: asyncio.StreamWriter,
        loop: asyncio.AbstractEventLoop,
    ) -> None:
        self.id = next(self._ids)
        self.writer = writer
        self.loop = loop
        self.peer = writer.get_extra_info("peername")
        self._send_lock = asyncio.Lock()
        self._closed = False
        self.state_stream_task: Optional[asyncio.Task[Any]] = None
        self.active_client_count = 0
        self.connected_at = protocol.now_timestamp()
        self.last_received_at: Optional[float] = None
        self.last_sent_at: Optional[float] = None
        self._rate_window_started_at = loop.time()
        self._rate_window_count = 0

    def configure_socket(self, tcp_keepalive: bool) -> None:
        raw_socket = self.writer.get_extra_info("socket")
        if raw_socket is None or not tcp_keepalive:
            return
        try:
            raw_socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        except OSError:
            pass

    @property
    def closed(self) -> bool:
        return self._closed

    def note_received(self) -> None:
        self.last_received_at = protocol.now_timestamp()

    def status(self) -> Dict[str, Any]:
        return {
            "client_id": self.id,
            "peer": str(self.peer),
            "connected_at": self.connected_at,
            "last_received_at": self.last_received_at,
            "last_sent_at": self.last_sent_at,
            "state_stream_active": self.state_stream_task is not None,
        }

    async def send_json(self, payload: Dict[str, Any]) -> None:
        if self._closed:
            return

        data = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        data_bytes = data.encode("utf-8") + b"\n"

        async with self._send_lock:
            try:
                self.writer.write(data_bytes)
                await self.writer.drain()
                self.last_sent_at = protocol.now_timestamp()
            except (ConnectionError, RuntimeError):
                self._closed = True

    def send_threadsafe(self, payload: Dict[str, Any]) -> None:
        if self._closed:
            return
        asyncio.run_coroutine_threadsafe(self.send_json(payload), self.loop)

    def allow_request(self, max_requests_per_sec: float) -> bool:
        if max_requests_per_sec <= 0:
            return True

        now = self.loop.time()
        if now - self._rate_window_started_at >= 1.0:
            self._rate_window_started_at = now
            self._rate_window_count = 0

        self._rate_window_count += 1
        return self._rate_window_count <= max_requests_per_sec

    async def close(self) -> None:
        self._closed = True
        if self.state_stream_task is not None:
            self.state_stream_task.cancel()
        try:
            self.writer.close()
            await self.writer.wait_closed()
        except (ConnectionError, RuntimeError):
            pass


async def stream_state(
    bridge: AmrRosBridge,
    session: ClientSession,
    request_id: str,
    kind: str,
    interval_sec: float,
) -> None:
    try:
        while not session.closed:
            try:
                state = bridge.get_state_snapshot(kind)
            except ValueError as exc:
                await session.send_json(
                    protocol.make_error(
                        "subscribe_state",
                        request_id,
                        "invalid_kind",
                        str(exc),
                    )
                )
                return
            await session.send_json(
                protocol.make_state("subscribe_state", request_id, state)
            )
            await asyncio.sleep(interval_sec)
    except asyncio.CancelledError:
        return


async def send_invalid_kind(
    session: ClientSession,
    cmd: str,
    request_id: str,
    error: ValueError,
) -> None:
    await session.send_json(
        protocol.make_error(cmd, request_id, "invalid_kind", str(error))
    )


async def dispatch_message(
    bridge: AmrRosBridge,
    session: ClientSession,
    message: Dict[str, Any],
    arm_gateway: Optional["ArmGateway"] = None,
) -> None:
    cmd = str(message.get("cmd", "")).strip()
    request_id = str(message.get("request_id") or uuid.uuid4())

    if not cmd:
        await session.send_json(
            protocol.make_error(None, request_id, "missing_cmd", "cmd is required")
        )
        return

    if not bridge.is_authorized(message.get("token") or message.get("auth_token")):
        bridge.get_logger().warning(
            "Unauthorized TCP command rejected: client_id=%s peer=%s cmd=%s "
            "request_id=%s"
            % (session.id, session.peer, cmd, request_id)
        )
        await session.send_json(
            protocol.make_error(
                cmd,
                request_id,
                "unauthorized",
                "missing or invalid token",
            )
        )
        return

    bridge.get_logger().info(
        "TCP command received: client_id=%s peer=%s cmd=%s request_id=%s"
        % (session.id, session.peer, cmd, request_id)
    )

    if cmd in ("get_arm_status", "arm_status"):
        if arm_gateway is None:
            await session.send_json(
                protocol.make_error(
                    cmd,
                    request_id,
                    "arm_gateway_unavailable",
                    "arm readiness is not available",
                )
            )
            return
        await session.send_json(protocol.make_ack(cmd, request_id))
        await arm_gateway.send_status(request_id, session.send_threadsafe)
        return

    if cmd in ("reset_arm_estop", "arm_estop_reset"):
        if arm_gateway is None:
            await session.send_json(
                protocol.make_error(
                    cmd,
                    request_id,
                    "arm_gateway_unavailable",
                    "arm emergency-stop reset is not available",
                )
            )
            return
        await arm_gateway.reset_estop(request_id, session.send_threadsafe)
        return

    if cmd in ("prepare_arms", "arm_prepare"):
        if arm_gateway is None:
            await session.send_json(
                protocol.make_error(
                    cmd,
                    request_id,
                    "arm_gateway_unavailable",
                    "arm preparation is not available",
                )
            )
            return
        await arm_gateway.prepare(request_id, session.send_threadsafe)
        return

    if cmd in ("manual_arm_control", "arm_control"):
        if arm_gateway is None:
            await session.send_json(
                protocol.make_error(
                    cmd,
                    request_id,
                    "arm_gateway_unavailable",
                    "manual arm control is not available",
                )
            )
            return
        await arm_gateway.manual_control(request_id, message, session.send_threadsafe)
        return

    if cmd in ("run_arm_action", "arm_action"):
        if arm_gateway is None:
            await session.send_json(protocol.make_error(cmd, request_id, "arm_gateway_unavailable", "independent arm control is not available"))
            return
        await arm_gateway.run_action(request_id, message, session.send_threadsafe)
        return

    if cmd in ("move", "move_to_station"):
        await asyncio.to_thread(
            bridge.submit_move_to_station,
            request_id,
            message.get("station_id"),
            session.send_threadsafe,
            session.id,
            session.peer,
        )
        return

    if cmd in ("cancel_move", "cancel"):
        await asyncio.to_thread(
            bridge.cancel_active_move,
            request_id,
            session.send_threadsafe,
            session.id,
            session.peer,
        )
        return

    if cmd in ("get_battery_state", "battery", "battery_state"):
        await session.send_json(protocol.make_ack(cmd, request_id))
        await session.send_json(
            protocol.make_state(cmd, request_id, bridge.get_state_snapshot("battery"))
        )
        return

    if cmd in ("get_system_state", "system", "system_state"):
        await session.send_json(protocol.make_ack(cmd, request_id))
        await session.send_json(
            protocol.make_state(cmd, request_id, bridge.get_state_snapshot("system"))
        )
        return

    if cmd in ("get_state", "state"):
        kind = str(message.get("kind") or "all")
        try:
            state = bridge.get_state_snapshot(kind)
        except ValueError as exc:
            await send_invalid_kind(session, cmd, request_id, exc)
            return
        await session.send_json(protocol.make_ack(cmd, request_id))
        await session.send_json(protocol.make_state(cmd, request_id, state))
        return

    if cmd in ("get_status", "status"):
        await session.send_json(protocol.make_ack(cmd, request_id))
        status = bridge.get_runtime_status(
            active_clients=session.active_client_count
        )
        if arm_gateway is not None:
            status["arm_gateway"] = {"available": True}
        status["current_client"] = session.status()
        await session.send_json(
            protocol.make_status(
                cmd,
                request_id,
                status,
            )
        )
        return

    if cmd == "subscribe_state":
        kind = str(message.get("kind") or "all")
        try:
            bridge.get_state_snapshot(kind)
        except ValueError as exc:
            await send_invalid_kind(session, cmd, request_id, exc)
            return
        try:
            interval_sec = float(
                message.get("interval_sec") or bridge.state_publish_period_sec
            )
        except (TypeError, ValueError):
            await session.send_json(
                protocol.make_error(
                    cmd,
                    request_id,
                    "invalid_interval",
                    "interval_sec must be a number",
                )
            )
            return
        interval_sec = min(max(interval_sec, 0.1), 60.0)
        if session.state_stream_task is not None:
            session.state_stream_task.cancel()
        session.state_stream_task = asyncio.create_task(
            stream_state(bridge, session, request_id, kind, interval_sec)
        )
        await session.send_json(
            protocol.make_ack(
                cmd,
                request_id,
                accepted=True,
                kind=kind,
                interval_sec=interval_sec,
            )
        )
        return

    if cmd == "unsubscribe_state":
        if session.state_stream_task is not None:
            session.state_stream_task.cancel()
            session.state_stream_task = None
        await session.send_json(protocol.make_ack(cmd, request_id))
        return

    if cmd == "ping":
        await session.send_json(protocol.make_ack(cmd, request_id))
        await session.send_json(protocol.make_pong(cmd, request_id))
        return

    await session.send_json(
        protocol.make_error(cmd, request_id, "unknown_cmd", "unknown cmd: %s" % cmd)
    )


async def handle_client(
    bridge: AmrRosBridge,
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
    active_sessions: Set[ClientSession],
    arm_gateway: Optional["ArmGateway"] = None,
) -> None:
    loop = asyncio.get_running_loop()
    session = ClientSession(writer, loop)
    session.configure_socket(bridge.tcp_keepalive)
    session.active_client_count = len(active_sessions) + 1

    if bridge.max_clients > 0 and len(active_sessions) >= bridge.max_clients:
        bridge.get_logger().warning(
            "Reject TCP client because max_clients reached: peer=%s active=%s "
            "max_clients=%s"
            % (session.peer, len(active_sessions), bridge.max_clients)
        )
        await session.send_json(
            protocol.make_error(
                None,
                None,
                "too_many_clients",
                "too many TCP clients connected",
            )
        )
        await session.close()
        return

    active_sessions.add(session)
    bridge.get_logger().info(
        "TCP client connected: client_id=%s peer=%s active_clients=%s"
        % (session.id, session.peer, len(active_sessions))
    )

    await session.send_json(protocol.make_hello(session.id))

    try:
        while not session.closed:
            if bridge.client_idle_timeout_sec > 0:
                line = await asyncio.wait_for(
                    reader.readline(),
                    timeout=bridge.client_idle_timeout_sec,
                )
            else:
                line = await reader.readline()
            if not line:
                break
            session.note_received()
            if len(line) > bridge.max_line_bytes:
                await session.send_json(
                    protocol.make_error(
                        None,
                        None,
                        "line_too_large",
                        "JSON line exceeds max_line_bytes",
                    )
                )
                continue
            text = line.decode("utf-8", errors="replace").strip()
            if not text:
                continue
            try:
                message = json.loads(text)
            except json.JSONDecodeError as exc:
                await session.send_json(
                    protocol.make_error(None, None, "invalid_json", str(exc))
                )
                continue
            if not isinstance(message, dict):
                await session.send_json(
                    protocol.make_error(
                        None,
                        None,
                        "invalid_message",
                        "JSON must be an object",
                    )
                )
                continue
            command = str(message.get("cmd") or "").strip().lower()
            if command not in protocol.RATE_LIMIT_EXEMPT_COMMANDS and not session.allow_request(
                bridge.max_requests_per_sec
            ):
                bridge.get_logger().warning(
                    "Rate limit exceeded: client_id=%s peer=%s max_requests_per_sec=%s"
                    % (session.id, session.peer, bridge.max_requests_per_sec)
                )
                await session.send_json(
                    protocol.make_error(
                        str(message.get("cmd", "")) or None,
                        str(message.get("request_id") or uuid.uuid4()),
                        "rate_limited",
                        "too many requests",
                    )
                )
                continue
            session.active_client_count = len(active_sessions)
            await dispatch_message(bridge, session, message, arm_gateway)
    except asyncio.LimitOverrunError:
        await session.send_json(
            protocol.make_error(
                None,
                None,
                "line_too_large",
                "JSON line exceeds reader limit",
            )
        )
    except ValueError as exc:
        await session.send_json(
            protocol.make_error(None, None, "line_too_large", str(exc))
        )
    except (ConnectionError, asyncio.IncompleteReadError):
        pass
    except asyncio.TimeoutError:
        bridge.get_logger().warning(
            "TCP client idle timeout: client_id=%s peer=%s timeout_sec=%s"
            % (session.id, session.peer, bridge.client_idle_timeout_sec)
        )
    finally:
        active_sessions.discard(session)
        bridge.note_client_disconnected(session.id, session.peer)
        await session.close()
        bridge.get_logger().info(
            "TCP client disconnected: client_id=%s peer=%s active_clients=%s"
            % (session.id, session.peer, len(active_sessions))
        )


async def run_tcp_server(
    bridge: AmrRosBridge,
    arm_gateway: Optional["ArmGateway"] = None,
) -> None:
    active_sessions: Set[ClientSession] = set()

    server = await asyncio.start_server(
        lambda reader, writer: handle_client(
            bridge,
            reader,
            writer,
            active_sessions,
            arm_gateway,
        ),
        bridge.host,
        bridge.port,
        limit=bridge.max_line_bytes,
    )

    sockets: list[Any] = list(server.sockets or ())
    addresses = ", ".join(str(sock.getsockname()) for sock in sockets)
    bridge.get_logger().info("TCP server listening on %s" % addresses)

    async with server:
        await server.serve_forever()
