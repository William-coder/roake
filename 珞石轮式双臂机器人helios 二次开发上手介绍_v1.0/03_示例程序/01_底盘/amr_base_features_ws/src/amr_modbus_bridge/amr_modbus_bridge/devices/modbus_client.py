import itertools
import re
import socket
import struct
import threading
from typing import List, Optional, Tuple


class ModbusError(Exception):
    pass


class ModbusTcpClient:
    def __init__(
        self,
        host: str,
        port: int = 502,
        *,
        unit_id: int = 1,
        timeout_sec: float = 3.0,
        retries: int = 1,
    ) -> None:
        self.host = str(host).strip()
        self.port = int(port)
        self.unit_id = int(unit_id)
        self.timeout_sec = float(timeout_sec)
        self.retries = int(retries)
        if not self.host:
            raise ValueError("Modbus host must not be empty")
        if not 1 <= self.port <= 65535:
            raise ValueError("Modbus port must be in range 1..65535")
        if not 0 <= self.unit_id <= 255:
            raise ValueError("Modbus unit_id must be in range 0..255")
        if self.timeout_sec <= 0:
            raise ValueError("Modbus timeout_sec must be > 0")
        if self.retries < 0:
            raise ValueError("Modbus retries must be >= 0")
        self._transaction_ids = itertools.count(1)
        self._lock = threading.RLock()
        self._socket: Optional[socket.socket] = None

    @property
    def connected(self) -> bool:
        with self._lock:
            return self._socket is not None

    def connect(self) -> None:
        """Open the TCP session now; normal requests connect lazily."""

        with self._lock:
            self._connect_locked()

    def close(self) -> None:
        """Release the persistent TCP session."""

        with self._lock:
            self._disconnect_locked()

    def read_holding_registers(self, address: int, quantity: int = 1) -> List[int]:
        self._validate_address(address)
        if quantity <= 0 or quantity > 125:
            raise ValueError("quantity must be in range 1..125")
        if int(address) + int(quantity) > 65536:
            raise ValueError("register range exceeds Modbus address space")

        payload = struct.pack(">HH", int(address), int(quantity))
        response = self._request(3, payload)
        if not response:
            raise ModbusError("empty read_holding_registers response")
        byte_count = response[0]
        expected = quantity * 2
        if byte_count != expected:
            raise ModbusError(
                "unexpected byte count: got %s expected %s" % (byte_count, expected)
            )
        if len(response) != 1 + expected:
            raise ModbusError(
                "unexpected register payload length: got %s expected %s"
                % (len(response), 1 + expected)
            )
        return list(struct.unpack(">%sH" % quantity, response[1 : 1 + expected]))

    def write_register(self, address: int, value: int) -> None:
        self._validate_address(address)
        payload = struct.pack(">HH", int(address), int(value) & 0xFFFF)
        response = self._request(6, payload)
        if response != payload:
            raise ModbusError("unexpected write_register echo")

    def read_coils(self, address: int, quantity: int = 1) -> List[bool]:
        self._validate_address(address)
        if quantity <= 0 or quantity > 2000:
            raise ValueError("quantity must be in range 1..2000")
        if int(address) + int(quantity) > 65536:
            raise ValueError("coil range exceeds Modbus address space")

        payload = struct.pack(">HH", int(address), int(quantity))
        response = self._request(1, payload)
        if not response:
            raise ModbusError("empty read_coils response")
        byte_count = response[0]
        data = response[1 : 1 + byte_count]
        expected = (quantity + 7) // 8
        if byte_count != expected or len(data) != expected:
            raise ModbusError(
                "unexpected coil payload length: byte_count=%s data=%s expected=%s"
                % (byte_count, len(data), expected)
            )
        values: List[bool] = []
        for index in range(quantity):
            byte = data[index // 8]
            values.append(bool(byte & (1 << (index % 8))))
        return values

    def write_coil(self, address: int, value: bool) -> None:
        self._validate_address(address)
        coil_value = 0xFF00 if value else 0x0000
        payload = struct.pack(">HH", int(address), coil_value)
        response = self._request(5, payload)
        if response != payload:
            raise ModbusError("unexpected write_coil echo")

    def read_bit(self, address: str) -> bool:
        register, bit = parse_register_bit(address)
        value = self.read_holding_registers(register, 1)[0]
        return bool(value & (1 << bit))

    def write_bit(self, address: str, enabled: bool) -> None:
        register, bit = parse_register_bit(address)
        with self._lock:
            value = self.read_holding_registers(register, 1)[0]
            if enabled:
                value |= 1 << bit
            else:
                value &= ~(1 << bit)
            self.write_register(register, value)

    def _request(self, function_code: int, payload: bytes) -> bytes:
        with self._lock:
            last_error: Exception | None = None
            for _ in range(self.retries + 1):
                try:
                    return self._request_once(function_code, payload)
                except (OSError, ModbusError) as exc:
                    last_error = exc
                    # A timed-out or malformed response leaves stream framing
                    # uncertain. Reconnect before retrying, then keep the new
                    # session for subsequent requests.
                    self._disconnect_locked()
        raise ModbusError(str(last_error))

    @staticmethod
    def _validate_address(address: int) -> None:
        if not 0 <= int(address) <= 65535:
            raise ValueError("Modbus address must be in range 0..65535")

    def _request_once(self, function_code: int, payload: bytes) -> bytes:
        transaction_id = next(self._transaction_ids) & 0xFFFF
        pdu = bytes([function_code]) + payload
        header = struct.pack(">HHHB", transaction_id, 0, len(pdu) + 1, self.unit_id)

        sock = self._connect_locked()
        sock.sendall(header + pdu)
        response_header = read_exact(sock, 7)
        rx_transaction_id, protocol_id, length, unit_id = struct.unpack(
            ">HHHB",
            response_header,
        )
        if rx_transaction_id != transaction_id:
            raise ModbusError("transaction id mismatch")
        if protocol_id != 0:
            raise ModbusError("invalid protocol id: %s" % protocol_id)
        if length < 2:
            raise ModbusError("invalid response length: %s" % length)
        if unit_id != self.unit_id:
            raise ModbusError("unit id mismatch")

        response_pdu = read_exact(sock, length - 1)

        response_function = response_pdu[0]
        if response_function & 0x80:
            error_code = response_pdu[1] if len(response_pdu) > 1 else 0
            raise ModbusError(
                "modbus exception function=%s code=%s" % (function_code, error_code)
            )
        if response_function != function_code:
            raise ModbusError("function code mismatch")
        return response_pdu[1:]

    def _connect_locked(self) -> socket.socket:
        if self._socket is not None:
            return self._socket

        sock = socket.create_connection(
            (self.host, self.port),
            timeout=self.timeout_sec,
        )
        try:
            sock.settimeout(self.timeout_sec)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
            if hasattr(socket, "TCP_NODELAY"):
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except Exception:
            sock.close()
            raise
        self._socket = sock
        return sock

    def _disconnect_locked(self) -> None:
        sock = self._socket
        self._socket = None
        if sock is None:
            return
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        finally:
            sock.close()


def read_exact(sock: socket.socket, size: int) -> bytes:
    chunks = bytearray()
    while len(chunks) < size:
        chunk = sock.recv(size - len(chunks))
        if not chunk:
            raise ModbusError("connection closed while reading response")
        chunks.extend(chunk)
    return bytes(chunks)


def parse_register_bit(address: str) -> Tuple[int, int]:
    match = re.fullmatch(r"[Dd]?(\d+)\.(\d+)", str(address).strip())
    if not match:
        raise ValueError("bit address must look like D260.3")
    register = int(match.group(1))
    bit = int(match.group(2))
    if bit < 0 or bit > 15:
        raise ValueError("bit index must be in range 0..15")
    return register, bit
