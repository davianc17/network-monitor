import subprocess
import unittest
from unittest.mock import patch

from device import Device
from enrichment import (
    enrich_devices,
    enrich_hostnames,
    get_local_mac,
    get_manufacturer,
    is_locally_administered,
    lookup_hostname,
)


class EnrichmentTests(unittest.TestCase):
    def test_locally_administered_bit_detection(self):
        self.assertTrue(is_locally_administered("02:00:00:00:00:01"))
        self.assertTrue(is_locally_administered("da:11:22:33:44:55"))
        self.assertFalse(is_locally_administered("00:11:22:33:44:55"))
        self.assertFalse(is_locally_administered(None))
        self.assertFalse(is_locally_administered("zz:11:22:33:44:55"))

    @patch("enrichment.vendor_parser")
    def test_manufacturer_skips_missing_and_laa_macs(self, parser):
        parser.get_manuf_long.return_value = "Example Corp"
        self.assertIsNone(get_manufacturer(None))
        self.assertIsNone(get_manufacturer("02:00:00:00:00:01"))
        self.assertEqual(get_manufacturer("00:11:22:33:44:55"), "Example Corp")
        parser.get_manuf_long.return_value = None
        parser.get_manuf.return_value = "Example"
        self.assertEqual(get_manufacturer("00:11:22:33:44:55"), "Example")

    @patch("enrichment.subprocess.run")
    def test_get_local_mac_rejects_malformed_and_malicious_ips_before_subprocess(self, run):
        for bad_ip in (
            "192.0.2.1'; Write-Host pwned; '",
            "192.0.2.1`nCalc",
            "$(whoami)",
            "999.0.0.1",
            "not-an-ip",
            "",
            None,
        ):
            with self.subTest(bad_ip=bad_ip):
                self.assertIsNone(get_local_mac(bad_ip))
        run.assert_not_called()

    @patch("enrichment.subprocess.run")
    def test_get_local_mac_validates_output_and_handles_subprocess_error(self, run):
        run.return_value.stdout = "AA-BB-CC-DD-EE-FF\n"
        self.assertEqual(get_local_mac("192.0.2.10"), "aa:bb:cc:dd:ee:ff")
        command = run.call_args.args[0]
        self.assertEqual(command[:3], ["powershell", "-NoProfile", "-Command"])
        self.assertIn("-AddressFamily IPv4 -IPAddress '192.0.2.10'", command[3])

        run.return_value.stdout = "invalid-output"
        self.assertIsNone(get_local_mac("192.0.2.10"))

        run.side_effect = subprocess.TimeoutExpired(cmd="powershell", timeout=10)
        self.assertIsNone(get_local_mac("192.0.2.10"))

    @patch("enrichment.get_manufacturer", return_value="Example Corp")
    @patch("enrichment.get_local_mac", return_value="00:11:22:33:44:55")
    def test_enrich_devices_sets_local_mac_laa_and_vendor(self, local_mac, manufacturer):
        devices = [
            Device("192.0.2.10", mac=None),
            Device("192.0.2.20", mac="02:00:00:00:00:20"),
        ]
        result = enrich_devices(devices, "192.0.2.10")
        self.assertTrue(result[0].is_local)
        self.assertEqual(result[0].mac, "00:11:22:33:44:55")
        self.assertFalse(result[0].locally_administered)
        self.assertEqual(result[0].manufacturer, "Example Corp")
        self.assertFalse(result[1].is_local)
        self.assertTrue(result[1].locally_administered)
        local_mac.assert_called_once_with("192.0.2.10")
        self.assertEqual(manufacturer.call_count, 2)

    @patch("enrichment.resolve_hostname", return_value="gw.example.test")
    def test_lookup_hostname_delegates_to_discovery_resolver(self, resolver):
        self.assertEqual(lookup_hostname("192.0.2.1"), "gw.example.test")
        resolver.assert_called_once_with("192.0.2.1")

    @patch("enrichment.lookup_hostname", side_effect=lambda ip: f"name-{ip.rsplit('.', 1)[1]}")
    def test_enrich_hostnames_populates_devices(self, lookup):
        devices = [Device("192.0.2.1"), Device("192.0.2.2")]
        enrich_hostnames(devices, max_workers=2)
        self.assertEqual([d.hostname for d in devices], ["name-1", "name-2"])
        self.assertEqual(lookup.call_count, 2)


if __name__ == "__main__":
    unittest.main()
