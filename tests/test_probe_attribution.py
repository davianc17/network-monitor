import ctypes
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock, patch

from scapy.layers.inet import ICMP, IP
from scapy.layers.l2 import ARP, Ether

from models import PingResult
from probe_attribution import ProbeRegistry, TOKEN_SIZE
from windows_probe import WindowsEchoSender


SOURCE = "192.0.2.1"
TARGET = "192.0.2.2"
ADAPTER = "test-adapter"


def echo(payload, *, source=SOURCE, target=TARGET, kind=8, **ip_fields):
    frame = (
        Ether(src="02:00:00:00:00:01", dst="02:00:00:00:00:02")
        / IP(src=source, dst=target, **ip_fields)
        / ICMP(type=kind)
        / payload
    )
    return Ether(bytes(frame))


class ProbeRegistryTests(unittest.TestCase):
    def test_matches_echo_in_both_directions(self):
        registry = ProbeRegistry()
        token = registry.register(ADAPTER, SOURCE, TARGET, 2)
        self.assertTrue(registry.matches(echo(token), ADAPTER))
        reply = echo(token, source=TARGET, target=SOURCE, kind=0)
        self.assertTrue(registry.matches(reply, ADAPTER))

    def test_leaves_unrelated_and_ambiguous_traffic_unmatched(self):
        registry = ProbeRegistry()
        token = registry.register(ADAPTER, SOURCE, TARGET, 2)
        for packet in (
            echo(b"x" * TOKEN_SIZE),
            echo(token, kind=0),
            echo(token, target="192.0.2.3"),
            echo(token, flags="MF"),
            echo(token, kind=3),
            echo(token + b"x"),
            echo(token[:-1]),
            ARP(),
        ):
            with self.subTest(packet=packet.summary()):
                self.assertFalse(registry.matches(packet, ADAPTER))
        self.assertFalse(registry.matches(echo(token), "other-adapter"))

    def test_expiry_boundary_releases_capacity(self):
        clock = Mock(return_value=10.0)
        registry = ProbeRegistry(capacity=1, clock=clock)
        token = registry.register(ADAPTER, SOURCE, TARGET, 2)
        self.assertIsNone(registry.register(ADAPTER, SOURCE, TARGET, 2))
        clock.return_value = 11.99
        self.assertTrue(registry.matches(echo(token), ADAPTER))
        clock.return_value = 12.0
        self.assertFalse(registry.matches(echo(token), ADAPTER))
        token = registry.register(ADAPTER, SOURCE, TARGET, 2)
        clock.return_value = 14.0
        self.assertIsNotNone(registry.register(ADAPTER, SOURCE, TARGET, 2))
        self.assertFalse(registry.matches(echo(token), ADAPTER))

    def test_concurrent_registrations_keep_capacity(self):
        registry = ProbeRegistry(capacity=16)

        def register_and_match(_):
            token = registry.register(ADAPTER, SOURCE, TARGET, 10)
            return token, token is not None and registry.matches(echo(token), ADAPTER)

        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(register_and_match, range(64)))
        matches = {token for token, matched in results if matched}
        self.assertEqual(len(matches), 16)
        self.assertEqual(sum(token is not None for token, _ in results), 16)


class WindowsEchoSenderTests(unittest.TestCase):
    def setUp(self):
        self.sender = object.__new__(WindowsEchoSender)
        self.sender._api = Mock()
        self.sender._api.IcmpCreateFile.return_value = 42
        self.registry = ProbeRegistry()

    def test_registers_before_call_and_returns_ping_result(self):
        def send(handle, event, callback, context, source, target, request,
                 request_size, options, reply, reply_size, timeout):
            self.assertEqual(source.to_bytes(4, "little"), b"\xc0\x00\x02\x01")
            self.assertEqual(target.to_bytes(4, "little"), b"\xc0\x00\x02\x02")
            self.assertEqual(request_size, TOKEN_SIZE)
            self.assertEqual(timeout, 1000)
            token = bytes(request)
            self.assertTrue(self.registry.matches(echo(token), ADAPTER))
            (ctypes.c_uint32 * 3).from_buffer(reply)[:] = [target, 0, 15]
            return 1

        self.sender._api.IcmpSendEcho2Ex.side_effect = send
        self.assertEqual(
            self.sender.send(self.registry, ADAPTER, SOURCE, TARGET),
            PingResult(ip=TARGET, responsive=True, latency_ms=15.0),
        )
        self.sender._api.IcmpCloseHandle.assert_called_once_with(42)

    @unittest.skipUnless(os.name == "nt", "Requires Windows last-error handling")
    def test_timeout_and_operational_error_are_distinct(self):
        self.sender._api.IcmpSendEcho2Ex.return_value = 0
        with patch("windows_probe.ctypes.get_last_error", return_value=11010):
            self.assertEqual(
                self.sender.send(self.registry, ADAPTER, SOURCE, TARGET),
                PingResult(ip=TARGET, responsive=False),
            )
        with patch("windows_probe.ctypes.get_last_error", return_value=5):
            with self.assertRaises(OSError):
                self.sender.send(self.registry, ADAPTER, SOURCE, TARGET)
        self.assertEqual(self.sender._api.IcmpCloseHandle.call_count, 2)

    def test_capacity_exhaustion_does_not_send(self):
        registry = ProbeRegistry(capacity=1)
        registry.register(ADAPTER, SOURCE, TARGET, 10)
        with self.assertRaisesRegex(RuntimeError, "registry is full"):
            self.sender.send(registry, ADAPTER, SOURCE, TARGET)
        self.sender._api.IcmpSendEcho2Ex.assert_not_called()
        self.sender._api.IcmpCloseHandle.assert_called_once_with(42)

    @unittest.skipUnless(os.name == "nt", "Requires Windows IP Helper")
    def test_native_handle_can_be_opened_without_sending(self):
        sender = WindowsEchoSender()
        handle = sender._open_handle()
        sender._close_handle(handle)
