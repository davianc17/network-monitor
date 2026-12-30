import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import database
from alerts import acknowledge_alert, create_alert, get_alerts, initialize_alerts
from assets import get_assets, initialize_assets, label_asset, update_assets
from detection import evaluate_scan
from device import Device
from models import PingResult
from retention import capture_protections, classify, preview, scan_protections
from traffic_database import initialize_traffic_database
from traffic_detection import compare_traffic_attribution, evaluate_traffic

from db_support import DatabaseTestCase, HOST_IP, HOST_MAC, LOCAL_IP


OLD = "2026-01-01T00:00:00+00:00"
NOW = datetime(2026, 12, 29, tzinfo=timezone.utc)


class RetentionTests(DatabaseTestCase):
    def seed(self):
        device = Device(HOST_IP, HOST_MAC, icmp_responsive=True)
        for _ in range(10):
            scan = database.save_scan(LOCAL_IP, 1, [PingResult(HOST_IP, True, 1)], [device])
        update_assets([device], LOCAL_IP, 2)
        label_asset(get_assets()[0]["id"], "Preserved asset")
        alert = create_alert("SYNTHETIC", "low", HOST_IP, "Evidence", scan_id=3)
        acknowledge_alert(alert)
        with closing(database.get_connection()) as connection, connection:
            # Normalize synthetic timestamps and store compatible and incompatible durations.
            connection.execute("UPDATE scans SET timestamp = ?", (OLD,))
            connection.executemany("""
                INSERT INTO traffic_captures (
                    id, timestamp, local_ip, duration_seconds, packets,
                    total_bytes, inbound_bytes, outbound_bytes, other_bytes
                ) VALUES (?, ?, ?, ?, ?, ?, 0, ?, 0)
            """, [(number, OLD, LOCAL_IP, 5 if number == 4 else 30,
                   6000 if number >= 39 else 30, 2220, 2220) for number in range(1, 41)])
            connection.execute("""
                INSERT INTO traffic_attribution VALUES (1, 'synthetic', 'v1', 0, 0, 0, 0),
                    (40, 'synthetic', 'v1', 0, 0, 0, 0)
            """)
        create_alert("HISTORICAL", "low", LOCAL_IP, "Capture evidence", capture_id=2)
        return scan, device

    def test_preview_is_non_destructive_and_protects_dependencies(self):
        self.seed()
        path = database.DB_PATH
        unlimited = preview(path)
        self.assertEqual(unlimited["scans"]["unlimited"], 10)
        self.assertEqual(unlimited["traffic_captures"]["eligible"], 0)
        plan = preview(path, scan_days=30, capture_days=30)
        self.assertEqual(plan["scans"]["protection_reasons"]["asset_reference"], 1)
        self.assertEqual(plan["scans"]["protection_reasons"]["previously_responsive"], 1)
        self.assertEqual(plan["traffic_captures"]["protection_reasons"]["alert_evidence"], 1)
        self.assertGreater(plan["traffic_captures"]["eligible"], 0)
        self.assertEqual(self.query("SELECT COUNT(*) FROM traffic_captures"), [(40,)])
        self.assertEqual(self.query("PRAGMA foreign_key_check"), [])

    def test_projection_preserves_current_detector_outcomes_without_deletion(self):
        scan_id, device = self.seed()
        source = database.DB_PATH
        projected = source.with_name("projected.db")
        active_result = PingResult(HOST_IP, True, 1)
        evaluate_scan(scan_id, LOCAL_IP, [active_result], [device], gateway=None)
        comparison = compare_traffic_attribution(40)
        raw = evaluate_traffic(40)
        original_alerts = sorted(get_alerts(), key=lambda item: item["rule"])

        with closing(database.get_connection(read_only=True)) as original:
            _, scans = classify(original.execute("SELECT id, timestamp FROM scans"),
                                scan_protections(original), NOW)
            _, captures = classify(original.execute("SELECT id, timestamp FROM traffic_captures"),
                                   capture_protections(original), NOW)
            self.assertTrue(scans and captures)
            with patch.object(database, "DB_PATH", projected):
                database.initialize_database()
                initialize_traffic_database()
                initialize_assets()
                initialize_alerts()
                with closing(database.get_connection()) as target, target:
                    for table, key, omitted in (
                        ("scans", "id", scans), ("ping_observations", "scan_id", scans),
                        ("device_observations", "scan_id", scans),
                        ("traffic_captures", "id", captures), ("traffic_protocols", "capture_id", captures),
                        ("traffic_flows", "capture_id", captures), ("traffic_attribution", "capture_id", captures),
                        ("assets", "id", set()), ("alerts", "id", set()),
                    ):
                        cursor = original.execute(f"SELECT * FROM {table}")
                        columns = [column[0] for column in cursor.description]
                        placeholders = ", ".join("?" for _ in columns)
                        target.executemany(f"INSERT INTO {table} VALUES ({placeholders})",
                                           (row for row in cursor if row[columns.index(key)] not in omitted))
                    self.assertEqual(target.execute("PRAGMA foreign_key_check").fetchall(), [])
                self.assertEqual(get_assets()[0]["custom_label"], "Preserved asset")
                self.assertEqual(compare_traffic_attribution(40), comparison)
                self.assertEqual(evaluate_traffic(40), raw)
                evaluate_scan(scan_id, LOCAL_IP, [active_result], [device], gateway=None)
                self.assertEqual(sorted(get_alerts(), key=lambda item: item["rule"]), original_alerts)

    def test_invalid_time_and_absent_database_are_handled_conservatively(self):
        summary, eligible = classify([(1, "invalid")], {}, NOW)
        self.assertEqual(summary["protection_reasons"], {"invalid_timestamp": 1})
        self.assertEqual(eligible, set())
        path = Path(database.DB_PATH).with_name("missing.db")
        with self.assertRaises(sqlite3.OperationalError):
            preview(path)
        self.assertFalse(path.exists())
