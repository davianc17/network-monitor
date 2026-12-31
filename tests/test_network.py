import ipaddress
import unittest
from unittest.mock import patch

from network import (
    calculate_broadcast_address, calculate_network_address,
    generate_host_addresses, int_to_ip, ip_to_int,
)
from network_config import get_active_adapter, get_network_config


class SubnetTests(unittest.TestCase):
    def test_bounds_and_usable_hosts(self):
        for ip, mask in (
            ("192.0.2.7", "255.255.255.0"),
            ("198.51.100.142", "255.255.255.192"),
            ("203.0.113.130", "255.255.255.252"),
            ("198.51.101.1", "255.255.254.0"),
        ):
            with self.subTest(ip=ip, mask=mask):
                expected = ipaddress.IPv4Network((ip, mask), strict=False)
                self.assertEqual(calculate_network_address(ip, mask), str(expected.network_address))
                self.assertEqual(calculate_broadcast_address(ip, mask), str(expected.broadcast_address))
                self.assertEqual(generate_host_addresses(ip, mask), list(map(str, expected.hosts())))

    def test_network_and_broadcast_are_excluded_for_small_ranges(self):
        for mask in ("255.255.255.254", "255.255.255.255"):
            with self.subTest(mask=mask):
                self.assertEqual(generate_host_addresses("192.0.2.0", mask), [])

    def test_conversion_round_trips_and_rejects_invalid_inputs(self):
        for address in ("0.0.0.0", "192.0.2.129", "255.255.255.255"):
            with self.subTest(address=address):
                number = ip_to_int(address)
                self.assertEqual(number, int(ipaddress.IPv4Address(address)))
                self.assertEqual(int_to_ip(number), address)
        for bad_ip in (
            "192.0.invalid.1",
            "192.0.2.256",
            "192.0.2.-1",
            "192.0.2",
            "192.0.2.1.5",
            " 192.0.2.1",
            "192.0.2.1 ",
            "",
            None,
        ):
            with self.subTest(bad_ip=bad_ip), self.assertRaises(ValueError):
                ip_to_int(bad_ip)
        for bad_number in (-1, 0x100000000, True, "123"):
            with self.subTest(bad_number=bad_number), self.assertRaises(ValueError):
                int_to_ip(bad_number)
        with self.assertRaises(ValueError):
            calculate_network_address("192.0.2.1", "255.255.255.999")
        with self.assertRaises(ValueError):
            generate_host_addresses("300.0.2.1", "255.255.255.0")


class NetworkAdapterTests(unittest.TestCase):
    @patch("network_config.subprocess.run")
    def test_skips_invalid_masks_and_uses_ipv4_gateway_continuation(self, run):
        run.return_value.stdout = """
Ethernet adapter Invalid:
   IPv4 Address. . . . . . . . . . . : 198.51.100.5
   Subnet Mask . . . . . . . . . . . : 255.0.255.0
   Default Gateway . . . . . . . . . : 198.51.100.1

Ethernet adapter IPv6 Gateway Only:
   IPv4 Address. . . . . . . . . . . : 203.0.113.10
   Subnet Mask . . . . . . . . . . . : 255.255.255.0
   Default Gateway . . . . . . . . . : fe80::1%7

Wireless LAN adapter Dual Stack:
   IPv4 Address. . . . . . . . . . . : 192.0.2.10(Preferred)
   Subnet Mask . . . . . . . . . . . : 255.255.255.0
   Default Gateway . . . . . . . . . : fe80::1%4
                                       192.0.2.1
"""
        self.assertEqual(get_active_adapter(), {
            "name": "Wireless LAN adapter Dual Stack:",
            "ip": "192.0.2.10",
            "subnet mask": "255.255.255.0",
            "default gateway": "192.0.2.1",
        })

    @patch("network_config.subprocess.run")
    def test_parses_adapters_and_selects_first_with_ipv4_mask_and_gateway(self, run):
        run.return_value.stdout = """Windows IP Configuration

Ethernet adapter Disconnected:
   Media State . . . . . . . . . . . : Media disconnected

Ethernet adapter Isolated:
   IPv4 Address. . . . . . . . . . . : 198.51.100.5
   Subnet Mask . . . . . . . . . . . : 255.255.255.0
   Default Gateway . . . . . . . . . :

Wireless LAN adapter Test Wi-Fi:
   Link-local IPv6 Address . . . . . : fe80::1%4
   IPv4 Address. . . . . . . . . . . : 192.0.2.10
   Subnet Mask . . . . . . . . . . . : 255.255.255.0
   Default Gateway . . . . . . . . . : 192.0.2.1
"""
        adapters = get_network_config()
        self.assertEqual(len(adapters), 3)
        self.assertNotIn("ip", adapters[0])
        self.assertEqual(adapters[1]["default gateway"], "")
        self.assertEqual(get_active_adapter(), {
            "name": "Wireless LAN adapter Test Wi-Fi:",
            "ip": "192.0.2.10",
            "subnet mask": "255.255.255.0",
            "default gateway": "192.0.2.1",
        })
        run.assert_called_with(["ipconfig"], capture_output=True, text=True, check=True, timeout=10)

    @patch("network_config.subprocess.run")
    def test_returns_none_without_eligible_adapter(self, run):
        run.return_value.stdout = "Ethernet adapter Disconnected:\nMedia disconnected\n"
        self.assertIsNone(get_active_adapter())
