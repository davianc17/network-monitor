import unittest
from threading import Event
from types import SimpleNamespace
from unittest.mock import patch

from scapy.layers.dns import DNS, DNSQR
from scapy.layers.inet import ICMP, IP, TCP, UDP
from scapy.layers.inet6 import IPv6, IPv6ExtHdrHopByHop
from scapy.layers.l2 import ARP, Ether

from capture import (
    TrafficStats,
    capture_traffic,
    classify_protocol,
    get_capture_interface,
    process_packet,
)
from network_config import CollectionUnavailable


LOCAL_MAC = "02:00:00:00:00:01"
REMOTE_MAC = "02:00:00:00:00:02"
OTHER_MAC = "02:00:00:00:00:03"


class CaptureTests(unittest.TestCase):
    def test_uses_outer_network_and_transport_headers_for_flows(self):
        ipv6 = IPv6(src="2001:db8::1", dst="2001:db8::2")
        inner = IP(src="192.0.2.1", dst="192.0.2.2") / UDP(sport=1234, dport=53) / DNS()
        tunneled = Ether(src=LOCAL_MAC, dst=REMOTE_MAC) / ipv6 / inner
        error = Ether(src=LOCAL_MAC, dst=REMOTE_MAC) / IP(src="198.51.100.1", dst="198.51.100.2") / ICMP(type=3) / inner
        extended = ipv6 / IPv6ExtHdrHopByHop() / UDP(sport=123, dport=456)

        stats = TrafficStats()
        for frame in (tunneled, error, extended):
            process_packet(frame, stats, LOCAL_MAC)

        self.assertEqual(stats.protocols, {"IPv6 Other": 1, "ICMP": 1, "UDP": 1})
        self.assertEqual(stats.flows, {
            ("2001:db8::1", "2001:db8::2", 0, 0, "IPv6 Other"): len(tunneled),
            ("198.51.100.1", "198.51.100.2", 0, 0, "ICMP"): len(error),
            ("2001:db8::1", "2001:db8::2", 123, 456, "UDP"): len(extended),
        })

    def test_classify_protocol_precedence(self):
        cases = (
            ("DNS", Ether() / IP() / UDP(dport=53) / DNS(qd=DNSQR(qname="example.test"))),
            ("ARP", Ether() / ARP(psrc="192.0.2.1", pdst="192.0.2.2")),
            ("ICMP", Ether() / IP() / ICMP()),
            ("TCP", Ether() / IP() / TCP(sport=443, dport=50000)),
            ("UDP", Ether() / IP() / UDP(sport=123, dport=123)),
            ("IPv6 Other", Ether() / IPv6(src="2001:db8::1", dst="2001:db8::2")),
            ("IPv4 Other", Ether() / IP(proto=47)),
            ("Other", Ether(type=0x88CC)),
        )
        for expected, packet in cases:
            with self.subTest(expected=expected):
                self.assertEqual(classify_protocol(packet), expected)

    def test_process_packet_directional_and_flow_accounting(self):
        stats = TrafficStats()
        outbound = Ether(src=LOCAL_MAC, dst=REMOTE_MAC) / IP(src="192.0.2.1", dst="192.0.2.2") / TCP(sport=50000, dport=443)
        inbound = Ether(src=REMOTE_MAC, dst=LOCAL_MAC) / IP(src="192.0.2.2", dst="192.0.2.1") / UDP(sport=53, dport=50001)
        other_l2 = Ether(src=REMOTE_MAC, dst=OTHER_MAC) / IPv6(src="2001:db8::2", dst="2001:db8::3")
        no_ether = IP(src="192.0.2.1", dst="192.0.2.1") / ICMP()
        arp_only = Ether(src=REMOTE_MAC, dst="ff:ff:ff:ff:ff:ff") / ARP(psrc="192.0.2.2", pdst="192.0.2.1")

        for pkt in (outbound, inbound, other_l2, no_ether, arp_only):
            process_packet(pkt, stats, LOCAL_MAC)

        self.assertEqual(stats.packets, 5)
        self.assertEqual(stats.outbound_bytes, len(outbound))
        self.assertEqual(stats.inbound_bytes, len(inbound))
        self.assertEqual(stats.other_bytes, len(other_l2) + len(no_ether) + len(arp_only))
        self.assertIn(("192.0.2.1", "192.0.2.2", 50000, 443, "TCP"), stats.flows)
        self.assertIn(("192.0.2.2", "192.0.2.1", 53, 50001, "UDP"), stats.flows)
        self.assertIn(("2001:db8::2", "2001:db8::3", 0, 0, "IPv6 Other"), stats.flows)
        # Self-addressed packet only counts endpoint once.
        self.assertEqual(
            stats.endpoints["192.0.2.1"],
            len(outbound) + len(inbound) + len(no_ether),
        )

    def test_get_capture_interface_matches_ip_or_raises(self):
        fake = SimpleNamespace(ip="192.0.2.1", mac=LOCAL_MAC, network_name="iface0", description="Test")
        with patch("capture.conf") as conf:
            conf.ifaces.values.return_value = [fake]
            self.assertIs(get_capture_interface("192.0.2.1"), fake)
            with self.assertRaises(CollectionUnavailable):
                get_capture_interface("198.51.100.1")

    def test_capture_traffic_returns_stats_and_discards_when_stopped(self):
        fake = SimpleNamespace(ip="192.0.2.1", mac=LOCAL_MAC, network_name="iface0", description="Test")
        stop = Event()
        with (
            patch("capture.get_capture_interface", return_value=fake),
            patch("capture.sniff") as sniff,
            patch("capture.time.monotonic", side_effect=[10.0, 15.0, 20.0]),
        ):
            def emit(*, prn, **_):
                prn(Ether(src=LOCAL_MAC, dst=REMOTE_MAC) / IP(src="192.0.2.1", dst="192.0.2.2") / ICMP())

            sniff.side_effect = emit
            stats = capture_traffic("192.0.2.1", duration=5, stop_event=stop)
            self.assertEqual(stats.packets, 1)
            self.assertEqual(stats.duration, 5.0)

            stop.set()
            self.assertIsNone(capture_traffic("192.0.2.1", duration=5, stop_event=stop))


if __name__ == "__main__":
    unittest.main()
