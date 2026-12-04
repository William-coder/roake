from __future__ import annotations

import asyncio
import socket
import uuid
from itertools import count
from typing import Any, AsyncIterator, Dict, Optional, Set, TYPE_CHECKING

if TYPE_CHECKING:
    from ..ros.ros_bridge import AmrRosBridge

from ..core.network import is_loopback_host


SIMPLE_OK = "0"
SIMPLE_FAILED = "1"
SIMPLE_BUSY = "2"
SIMPLE_BAD_REQUEST = "9"


class SimpleClientSession:
    _ids = count(100001)

    def __init__(
        self,
        writer: asyncio.StreamWriter,
        loop: asyncio.AbstractEventLoop,
    ) -> None:
        self.id = next(self._ids)
        self.writer = writer
        self.loop = loop
        self.peer = writer.get_extra_info("peername")
        self._closed = False

    @property
    def closed(self) -> bool:
        return self._closed

    def configure_socket(self, tcp_keepalive: bool) -> None:
        raw_socket = self.writer.get_extra_info("socket")
        if raw_socket is None or not tcp_keepalive:
            return
        try:
            raw_socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        except OSError:
            pass

    async def send_code(self, code: str) -> None:
        if self._closed:
            return
        try:
            self.writer.write((code + "\n").encode("utf-8"))
            await self.writer.drain()
        except (ConnectionError, RuntimeError):
            self._closed = True

    async def close(self) -> None:
        self._closed = True
        try:
            self.writer.close()
            await self.writer.wait_closed()
        except (ConnectionError, RuntimeError):
            pass


def simple_code_from_bridge_message(message: Dict[str, Any]) -> Optional[str]:
    msg_type = message.get("type")
    error_code = str(message.get("error_code") or "")

    if msg_type == "ack" and message.get("accepted") is False:
        if message.get("active_request_id"):
            return SIMPLE_BUSY
        return SIMPLE_FAILED

    if msg_type == "error":
        if error_code == "invalid_station_id":
            return SIMPLE_BAD_REQUEST
        return SIMPLE_FAILED

    if msg_type == "result":
        if bool(message.get("success")) and bool(message.get("result")):
            return SIMPLE_OK
        return SIMPLE_FAILED

    return None


async def submit_simple_move(
    bridge: AmrRosBridge,
    session: SimpleClientSession,
    station_id: int,
) -> str:
    loop = asyncio.get_running_loop()
    request_id = "simple-%s" % uuid.uuid4()
    done: asyncio.Future[str] = loop.create_future()

    def finish(code: str) -> None:
        if not done.done():
            loop.call_soon_threadsafe(done.set_result, code)

    def receive_bridge_message(message: Dict[str, Any]) -> None:
        code = simple_code_from_bridge_message(message)
        if code is not None:
            finish(code)

    await asyncio.to_thread(
        bridge.submit_move_to_station,
        request_id,
        station_id,
        receive_bridge_message,
        session.id,
        session.peer,
    )

    return await done


async def read_simple_commands(
    reader: asyncio.StreamReader,
    max_line_bytes: int,
    *,
    idle_frame_sec: float = 0.2,
) -> AsyncIterator[bytes]:
    """Read newline commands and legacy bare integers without private internals."""

    pending = bytearray()
    while True:
        newline = pending.find(b"\n")
        if newline >= 0:
            line = bytes(pending[:newline])
            del pending[: newline + 1]
            yield line
            continue

        if len(pending) > max_line_bytes:
            line = bytes(pending)
            pending.clear()
            yield line
            continue

        try:
            chunk = await asyncio.wait_for(
                reader.read(min(4096, max_line_bytes + 1)),
                timeout=idle_frame_sec if pending else None,
            )
        except asyncio.TimeoutError:
            if pending:
                line = bytes(pending)
                pending.clear()
                yield line
            continue

        if chunk:
            pending.extend(chunk)
            continue
        if pending:
            yield bytes(pending)
        return


async def handle_simple_client(
    bridge: AmrRosBridge,
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
    active_sessions: Set[SimpleClientSession],
) -> None:
    loop = asyncio.get_running_loop()
    session = SimpleClientSession(writer, loop)
    session.configure_socket(bridge.tcp_keepalive)

    if bridge.max_clients > 0 and len(active_sessions) >= bridge.max_clients:
        bridge.get_logger().warning(
            "Reject simple TCP client because max_clients reached: peer=%s active=%s "
            "max_clients=%s"
            % (session.peer, len(active_sessions), bridge.max_clients)
        )
        await session.send_code(SIMPLE_BUSY)
        await session.close()
        return

    active_sessions.add(session)
    bridge.get_logger().info(
        "Simple TCP client connected: client_id=%s peer=%s active_clients=%s"
        % (session.id, session.peer, len(active_sessions))
    )

    try:
        async for line in read_simple_commands(reader, bridge.max_line_bytes):
            if session.closed:
                break
            if len(line) > bridge.max_line_bytes:
                await session.send_code(SIMPLE_BAD_REQUEST)
                continue

            text = line.decode("utf-8", errors="replace").strip()
            if not text:
                continue

            try:
                station_id = int(text)
            except ValueError:
                bridge.get_logger().warning(
                    "Invalid simple TCP command: client_id=%s peer=%s text=%r"
                    % (session.id, session.peer, text)
                )
                await session.send_code(SIMPLE_BAD_REQUEST)
                continue

            if station_id <= 0:
                await session.send_code(SIMPLE_BAD_REQUEST)
                continue

            bridge.get_logger().info(
                "Simple TCP move command received: client_id=%s peer=%s station_id=%s"
                % (session.id, session.peer, station_id)
            )
            code = await submit_simple_move(bridge, session, station_id)
            await session.send_code(code)
    except ValueError:
        await session.send_code(SIMPLE_BAD_REQUEST)
    except ConnectionError:
        pass
    finally:
        active_sessions.discard(session)
        bridge.note_client_disconnected(session.id, session.peer)
        await session.close()
        bridge.get_logger().info(
            "Simple TCP client disconnected: client_id=%s peer=%s active_clients=%s"
            % (session.id, session.peer, len(active_sessions))
        )


async def run_simple_tcp_server(bridge: AmrRosBridge) -> None:
    active_sessions: Set[SimpleClientSession] = set()

    if not is_loopback_host(bridge.simple_host):
        if not bridge.simple_allow_unauthenticated_remote:
            raise RuntimeError(
                "refusing to expose unauthenticated simple TCP control on "
                f"{bridge.simple_host}; bind to loopback or explicitly set "
                "simple_allow_unauthenticated_remote=true on an isolated control LAN"
            )
        bridge.get_logger().warning(
            "SECURITY WARNING: unauthenticated simple TCP control is exposed on %s:%s"
            % (bridge.simple_host, bridge.simple_port)
        )

    server = await asyncio.start_server(
        lambda reader, writer: handle_simple_client(
            bridge,
            reader,
            writer,
            active_sessions,
        ),
        bridge.simple_host,
        bridge.simple_port,
        limit=bridge.max_line_bytes,
    )

    sockets: list[Any] = list(server.sockets or ())
    addresses = ", ".join(str(sock.getsockname()) for sock in sockets)
    bridge.get_logger().info("Simple TCP server listening on %s" % addresses)

    async with server:
        await server.serve_forever()
