from __future__ import annotations

import socket
import struct
import unittest
from unittest.mock import patch

from amr_modbus_bridge.devices.modbus_client import ModbusTcpClient


class _FakeModbusSocket:
    def __init__(self, *, fail_first_send: bool = False) -> None:
        self.fail_first_send = fail_first_send
        self.requests = 0
        self.closed = False
        self.options: list[tuple[int, int, int]] = []
        self._response = bytearray()

    def settimeout(self, _timeout: float) -> None:
        pass

    def setsockopt(self, level: int, option: int, value: int) -> None:
        self.options.append((level, option, value))

    def sendall(self, request: bytes) -> None:
        self.requests += 1
        if self.fail_first_send and self.requests == 1:
            raise OSError("simulated stale connection")

        transaction_id, protocol_id, _length, unit_id = struct.unpack(
            ">HHHB", request[:7]
        )
        function_code = request[7]
        payload = request[8:]
        if function_code == 3:
            address, quantity = struct.unpack(">HH", payload)
            values = [address + offset for offset in range(quantity)]
            response_pdu = bytes([function_code, quantity * 2]) + struct.pack(
                ">%sH" % quantity, *values
            )
        elif function_code in (5, 6):
            response_pdu = bytes([function_code]) + payload
        else:
            raise AssertionError("unexpected function code %s" % function_code)

        response_header = struct.pack(
            ">HHHB",
            transaction_id,
            protocol_id,
            len(response_pdu) + 1,
            unit_id,
        )
        self._response.extend(response_header + response_pdu)

    def recv(self, size: int) -> bytes:
        data = bytes(self._response[:size])
        del self._response[:size]
        return data

    def shutdown(self, _how: int) -> None:
        pass

    def close(self) -> None:
        self.closed = True


class PersistentModbusClientTest(unittest.TestCase):
    def test_reuses_one_tcp_connection_for_multiple_requests(self) -> None:
        fake_socket = _FakeModbusSocket()
        with patch("socket.create_connection", return_value=fake_socket) as connect:
            client = ModbusTcpClient("192.0.2.10", retries=0)
            self.assertEqual(client.read_holding_registers(10), [10])
            self.assertEqual(client.read_holding_registers(11), [11])

            self.assertEqual(connect.call_count, 1)
            self.assertEqual(fake_socket.requests, 2)
            self.assertTrue(client.connected)
            self.assertIn(
                (socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1), fake_socket.options
            )

            client.close()
            self.assertFalse(client.connected)
            self.assertTrue(fake_socket.closed)

    def test_reconnects_once_after_a_stale_connection_fails(self) -> None:
        stale_socket = _FakeModbusSocket(fail_first_send=True)
        healthy_socket = _FakeModbusSocket()
        with patch(
            "socket.create_connection",
            side_effect=[stale_socket, healthy_socket],
        ) as connect:
            client = ModbusTcpClient("192.0.2.11", retries=1)
            self.assertEqual(client.read_holding_registers(20), [20])

            self.assertEqual(connect.call_count, 2)
            self.assertTrue(stale_socket.closed)
            self.assertTrue(client.connected)
            self.assertFalse(healthy_socket.closed)

    def test_read_modify_write_bit_uses_the_same_session(self) -> None:
        fake_socket = _FakeModbusSocket()
        with patch("socket.create_connection", return_value=fake_socket) as connect:
            client = ModbusTcpClient("192.0.2.12", retries=0)
            client.write_bit("D260.3", True)

            self.assertEqual(connect.call_count, 1)
            self.assertEqual(fake_socket.requests, 2)


if __name__ == "__main__":
    unittest.main()
