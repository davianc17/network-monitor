import unittest
from threading import Event
from unittest.mock import patch

from device import Device
from models import PingResult
from monitor import run_scan
from network_config import CollectionUnavailable
from tests.db_support import DatabaseTestCase, HOST_IP, HOST_MAC, LOCAL_IP


class MonitorTests(DatabaseTestCase):
    @patch("monitor.get_active_adapter", return_value=None)
    def test_run_scan_raises_without_active_adapter(self, _adapter):
        with self.assertRaises(CollectionUnavailable):
            run_scan()

    @patch("monitor.get_active_adapter", return_value={"ip": LOCAL_IP, "subnet mask": "255.255.255.255"})
    def test_run_scan_raises_without_usable_hosts(self, _adapter):
        with self.assertRaises(CollectionUnavailable):
            run_scan()

    def test_run_scan_persists_scan_assets_and_evaluates(self):
        adapter = {"ip": LOCAL_IP, "subnet mask": "255.255.255.252", "default gateway": HOST_IP}
        pings = [PingResult(HOST_IP, True, 4.0)]
        devices = [Device(HOST_IP, mac=HOST_MAC, icmp_responsive=True, arp_observed=True)]
        with (
            patch("monitor.get_active_adapter", return_value=adapter),
            patch("monitor.scan_network", return_value=pings),
            patch("monitor.discover_devices", return_value=devices),
            patch("monitor.enrich_devices", side_effect=lambda items, _ip: items),
            patch("monitor.enrich_hostnames", side_effect=lambda items: items) as hostnames,
        ):
            returned = run_scan(max_workers=2, resolve_names=True)
        self.assertEqual(len(returned), 1)
        hostnames.assert_called_once()
        self.assertEqual(self.query("SELECT COUNT(*) FROM scans"), [(1,)])
        self.assertEqual(self.query("SELECT COUNT(*) FROM assets"), [(1,)])

    def test_run_scan_aborts_before_persistence_when_stopped(self):
        adapter = {"ip": LOCAL_IP, "subnet mask": "255.255.255.252", "default gateway": HOST_IP}
        stop = Event()
        stop.set()
        with (
            patch("monitor.get_active_adapter", return_value=adapter),
            patch("monitor.scan_network", return_value=[]),
        ):
            self.assertEqual(run_scan(stop_event=stop), [])
        self.assertEqual(self.query("SELECT COUNT(*) FROM scans"), [(0,)])


if __name__ == "__main__":
    unittest.main()
