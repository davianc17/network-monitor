import sqlite3
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import database
from alerts import create_alert, record_resolved_scan_event, resolve_alert
from detection import detect_device_changes
from device import Device
from readiness import freshness, telemetry_status
from tests.db_support import DatabaseTestCase, HOST_IP, HOST_MAC, LOCAL_IP


class TransactionConsistencyTests(DatabaseTestCase):
    def test_detect_device_changes_rolls_back_atomically_on_mid_loop_failure(self):
        # First scan establishes baseline.
        first_devices = [Device(HOST_IP, mac=HOST_MAC, icmp_responsive=True, arp_observed=True)]
        database.save_scan(LOCAL_IP, 1.0, [], first_devices)

        second_devices = [
            Device("192.0.2.11", mac="02:00:00:00:00:11", icmp_responsive=True, arp_observed=True),
            Device("192.0.2.12", mac="02:00:00:00:00:12", icmp_responsive=True, arp_observed=True),
        ]
        scan_id = database.save_scan(LOCAL_IP, 1.0, [], second_devices)

        calls = 0
        original = record_resolved_scan_event

        def fail_second(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise sqlite3.OperationalError("simulated mid-loop write failure")
            return original(*args, **kwargs)

        with (
            patch("detection.record_resolved_scan_event", side_effect=fail_second),
            self.assertRaises(sqlite3.OperationalError),
        ):
            detect_device_changes(scan_id, LOCAL_IP, second_devices)

        # Because both writes shared one transaction, zero partial rows persist.
        self.assertEqual(self.query("SELECT COUNT(*) FROM alerts"), [(0,)])

    def test_caller_owned_connection_is_not_closed_and_rolls_back(self):
        scan_id = database.save_scan(LOCAL_IP, 1.0, [], [])
        connection = database.get_connection()
        try:
            with self.assertRaises(RuntimeError):
                with connection:
                    alert_id = create_alert(
                        "TEST_RULE", "low", HOST_IP, "msg", scan_id, connection=connection
                    )
                    self.assertIsNotNone(alert_id)
                    resolve_alert("TEST_RULE", HOST_IP, connection=connection)
                    raise RuntimeError("abort")
            # Connection must still be usable after helper calls.
            self.assertEqual(
                connection.execute("SELECT COUNT(*) FROM alerts").fetchone(), (0,)
            )
        finally:
            connection.close()


class ReadinessEdgeCaseTests(unittest.TestCase):
    def test_freshness_handles_naive_and_future_timestamps(self):
        now = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)
        self.assertEqual(freshness(("2026-12-30T12:00:00", 60), 60, 0, now)["state"], "unavailable")
        future = (now + timedelta(seconds=30)).isoformat()
        self.assertEqual(freshness((future, 60), 60, 0, now)["state"], "unavailable")
        self.assertEqual(freshness(("not-a-timestamp", 60), 60, 0, now)["state"], "unavailable")

    def test_telemetry_status_reports_unavailable_when_db_missing(self):
        with TemporaryDirectory() as tmp:
            missing = Path(tmp) / "does-not-exist.db"
            with patch.object(database, "DB_PATH", missing):
                status = telemetry_status(uptime=5)
        self.assertEqual(status["readiness"], "unavailable")
        self.assertEqual(status["active"]["state"], "unavailable")
        self.assertEqual(status["passive"]["state"], "unavailable")


if __name__ == "__main__":
    unittest.main()
