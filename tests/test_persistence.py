import sqlite3
from contextlib import closing

from alerts import acknowledge_alert, create_alert, get_alerts, initialize_alerts, resolve_alert
from assets import get_assets, label_asset, update_assets
from capture import TrafficStats
from database import configure_database, get_connection, save_scan
from device import Device
from models import PingResult
from traffic_database import save_traffic_capture

from db_support import DatabaseTestCase, HOST_IP, HOST_MAC, LOCAL_IP, OTHER_IP


class AssetPersistenceTests(DatabaseTestCase):
    def test_asset_upsert_preserves_identity_metadata_and_label(self):
        first = save_scan(LOCAL_IP, 1, [], [])
        initial = Device(HOST_IP, HOST_MAC, hostname="lab-device", manufacturer="Test Vendor")
        update_assets([initial, initial, Device("192.0.2.11")], LOCAL_IP, first)
        asset, = get_assets()
        self.assertEqual(asset["observations"], 1)
        self.assertTrue(label_asset(asset["id"], "Lab asset"))
        self.assertFalse(label_asset(900, "Missing"))

        latest = save_scan(LOCAL_IP, 1, [], [])
        update_assets([Device("192.0.2.12", HOST_MAC)], LOCAL_IP, latest)
        update_assets([initial], LOCAL_IP, first)
        updated, = get_assets()
        for key in ("id", "first_seen", "hostname", "manufacturer"):
            self.assertEqual(updated[key], asset[key])
        self.assertEqual(updated["custom_label"], "Lab asset")
        self.assertEqual((updated["current_ip"], updated["observations"]), ("192.0.2.12", 2))
        self.assertEqual(updated["last_scan_id"], latest)

    def test_same_mac_across_networks_has_separate_assets(self):
        for network in (LOCAL_IP, OTHER_IP):
            scan = save_scan(network, 1, [], [])
            update_assets([Device(HOST_IP, HOST_MAC)], network, scan)
        self.assertEqual({asset["network_scope"] for asset in get_assets()}, {LOCAL_IP, OTHER_IP})


class AlertPersistenceTests(DatabaseTestCase):
    def test_open_alert_replay_and_out_of_order_updates_are_idempotent(self):
        older, newer = [save_scan(LOCAL_IP, 1, [], []) for _ in range(2)]
        subject = f"{LOCAL_IP}:{HOST_IP}"
        original = create_alert("HIGH_LATENCY", "low", subject, "First", older)
        self.assertTrue(acknowledge_alert(original))
        self.assertFalse(acknowledge_alert(original))
        acknowledged_at = get_alerts()[0]["acknowledged_at"]

        self.assertEqual(create_alert("HIGH_LATENCY", "low", subject, "New", newer), original)
        self.assertEqual(create_alert("HIGH_LATENCY", "low", subject, "Replay", newer), original)
        self.assertEqual(create_alert("HIGH_LATENCY", "low", subject, "Old", older), original)
        current, = get_alerts()
        self.assertEqual((current["occurrences"], current["message"], current["scan_id"]), (2, "New", newer))
        self.assertEqual(current["acknowledged_at"], acknowledged_at)
        self.assertTrue(resolve_alert("HIGH_LATENCY", subject))
        self.assertFalse(resolve_alert("HIGH_LATENCY", subject))
        self.assertEqual(get_alerts()[0]["status"], "resolved")

    def test_alert_identity_includes_source_and_requires_one_telemetry_reference(self):
        scan = save_scan(LOCAL_IP, 1, [], [])
        capture = save_traffic_capture(LOCAL_IP, TrafficStats(duration=30))
        active = create_alert("TEST_RULE", "low", LOCAL_IP, "Synthetic active alert", scan)
        passive = create_alert("TEST_RULE", "low", LOCAL_IP, "Synthetic passive alert", capture_id=capture)
        self.assertNotEqual(active, passive)
        self.assertTrue(resolve_alert("TEST_RULE", LOCAL_IP, source="passive"))
        self.assertEqual([alert["id"] for alert in get_alerts(open_only=True)], [active])
        for references in ({}, {"scan_id": scan, "capture_id": capture}):
            with self.subTest(references=references):
                with self.assertRaisesRegex(ValueError, "exactly one"):
                    create_alert("TEST_RULE", "low", LOCAL_IP, "Invalid", **references)

    def create_legacy_alert(self, scan):
        with closing(get_connection()) as connection, connection:
            connection.executescript("""
                DROP TABLE alerts;
                CREATE TABLE alerts (
                    id INTEGER PRIMARY KEY, rule TEXT, severity TEXT, subject TEXT,
                    message TEXT, status TEXT, first_seen TEXT, last_seen TEXT,
                    resolved_at TEXT, occurrences INTEGER, scan_id INTEGER
                );
            """)
            connection.execute("""
                INSERT INTO alerts VALUES (
                    15, 'HIGH_LATENCY', 'low', 'synthetic-host', 'legacy sample',
                    'resolved', 'first', 'last', 'resolved', 4, ?
                )
            """, (scan,))

    def test_legacy_migration_preserves_identity_and_history(self):
        scan = save_scan(LOCAL_IP, 1, [], [])
        self.create_legacy_alert(scan)
        initialize_alerts()
        initialize_alerts()
        alert, = get_alerts()
        self.assertEqual((alert["id"], alert["source"], alert["scan_id"]), (15, "active", scan))
        self.assertEqual((alert["status"], alert["resolved_at"], alert["occurrences"]), ("resolved", "resolved", 4))
        self.assertEqual((alert["first_seen"], alert["last_seen"]), ("first", "last"))
        self.assertIsNone(alert["capture_id"])
        self.assertEqual(self.query("PRAGMA foreign_key_check"), [])
        self.assertEqual(self.query("SELECT name FROM sqlite_master WHERE name = 'alerts_legacy'"), [])

    def test_failed_legacy_migration_rolls_back_schema_and_data(self):
        self.create_legacy_alert(scan=999)
        original_columns = self.query("PRAGMA table_info(alerts)")
        original_rows = self.query("SELECT * FROM alerts")

        with self.assertRaises(sqlite3.IntegrityError):
            initialize_alerts()

        self.assertEqual(self.query("PRAGMA table_info(alerts)"), original_columns)
        self.assertEqual(self.query("SELECT * FROM alerts"), original_rows)
        self.assertEqual(self.query("SELECT name FROM sqlite_master WHERE name = 'alerts_legacy'"), [])


class TransactionTests(DatabaseTestCase):
    def test_scan_and_observations_roll_back_together(self):
        with closing(get_connection()) as connection, connection:
            connection.execute("""
                CREATE TRIGGER reject_device BEFORE INSERT ON device_observations
                BEGIN SELECT RAISE(ABORT, 'synthetic disk write rejection'); END
            """)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "synthetic"):
            save_scan(LOCAL_IP, 1, [PingResult(HOST_IP, True, 4)], [Device(HOST_IP, HOST_MAC)])
        for table in ("scans", "ping_observations", "device_observations"):
            with self.subTest(table=table):
                self.assertEqual(self.query(f"SELECT count(*) FROM {table}"), [(0,)])

    def test_wal_and_foreign_key_enforcement(self):
        configure_database()
        self.assertEqual(self.query("PRAGMA journal_mode"), [("wal",)])
        self.assertEqual(self.query("PRAGMA foreign_keys"), [(1,)])
        with self.assertRaises(sqlite3.IntegrityError):
            create_alert("TEST_RULE", "low", LOCAL_IP, "Missing scan", scan_id=999)
        self.assertEqual(get_alerts(), [])
        self.assertEqual(self.query("PRAGMA integrity_check"), [("ok",)])
