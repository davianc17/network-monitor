import unittest
from unittest.mock import patch

from discovery import discover_devices, get_arp_table, resolve_hostname
from models import PingResult


SAMPLE_ARP = """
Interface: 198.51.100.1 --- 0x2
  Internet Address      Physical Address      Type
  198.51.100.254        02-00-00-00-00-fe     dynamic

Interface: 192.0.2.10 --- 0x7
  Internet Address      Physical Address      Type
  192.0.2.1             02-00-00-00-00-01     dynamic
  192.0.2.2             02-00-00-00-00-02     static
  192.0.2.3             not-a-mac             dynamic
  192.0.2.4             02-00-00-00-00-04     dynamic extra
  invalid               02-00-00-00-00-05     dynamic
  192.0.2.999           02-00-00-00-00-06     dynamic
  192.0.2.20            AA-BB-CC-DD-EE-02     dynamic
  224.0.0.22            01-00-5e-00-00-16     static
Interface:
  192.0.2.21            02-00-00-00-00-21     dynamic
"""


class DiscoveryTests(unittest.TestCase):
    @patch("discovery.subprocess.run")
    def test_parses_only_dynamic_valid_macs_for_target_interface(self, run):
        run.return_value.stdout = SAMPLE_ARP
        table = get_arp_table("192.0.2.10")
        self.assertEqual(table, {
            "192.0.2.1": "02:00:00:00:00:01",
            "192.0.2.20": "aa:bb:cc:dd:ee:02",
        })
        run.assert_called_once_with(
            ["arp", "-a"], capture_output=True, text=True, check=True, timeout=10
        )

    @patch("discovery.socket.gethostbyaddr", return_value=("gw.example.test", [], []))
    def test_resolve_hostname_returns_name_or_none_on_error(self, lookup):
        self.assertEqual(resolve_hostname("192.0.2.1"), "gw.example.test")
        lookup.side_effect = OSError("not found")
        self.assertIsNone(resolve_hostname("192.0.2.2"))

    @patch("discovery.resolve_hostname", side_effect=lambda ip: f"host-{ip.rsplit('.', 1)[1]}")
    @patch("discovery.get_arp_table")
    def test_discover_devices_merges_ping_and_arp_sorted_numerically(self, arp, hostname):
        arp.return_value = {
            "192.0.2.2": "02:00:00:00:00:02",
            "192.0.2.10": "02:00:00:00:00:10",
        }
        pings = [
            PingResult("192.0.2.10", True, 2.5),
            PingResult("192.0.2.3", True, 1.0),
            PingResult("192.0.2.4", False, None),
        ]
        devices = discover_devices(pings, "192.0.2.1", resolve_names=True)
        self.assertEqual([d.ip for d in devices], ["192.0.2.2", "192.0.2.3", "192.0.2.10"])
        self.assertFalse(devices[0].icmp_responsive)
        self.assertTrue(devices[0].arp_observed)
        self.assertEqual(devices[0].mac, "02:00:00:00:00:02")
        self.assertTrue(devices[1].icmp_responsive)
        self.assertFalse(devices[1].arp_observed)
        self.assertIsNone(devices[1].mac)
        self.assertEqual(devices[2].latency_ms, 2.5)
        self.assertEqual(devices[2].hostname, "host-10")
        self.assertEqual(hostname.call_count, 3)


if __name__ == "__main__":
    unittest.main()
