import sqlite3
import sys
from contextlib import closing
from datetime import datetime, timedelta, timezone
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

import database
import main
from api import app
from alerts import acknowledge_alert, create_alert, get_alerts
from capture import TrafficStats
from config import CONFIG
from readiness import telemetry_status
from traffic_database import save_traffic_capture

from db_support import DatabaseTestCase, LOCAL_IP


class StatusTests(DatabaseTestCase):
    def test_cli_capture_duration_is_persisted_separately_from_elapsed_time(self):
        with (
            patch.object(sys, "argv", ["main.py", "--capture", "--duration", "95"]),
            patch("main.get_active_adapter", return_value={"ip": LOCAL_IP}),
            patch("main.capture_traffic", return_value=TrafficStats(duration=2)) as capture,
            patch("main.display_traffic"),
            patch("main.display_detections"),
        ):
            main.main()
        capture.assert_called_once_with(local_ip=LOCAL_IP, duration=95)
        self.assertEqual(self.query(
            "SELECT duration_seconds, scheduled_duration_seconds FROM traffic_captures"
        ), [(2, 95)])

    def test_effective_cadence_overrides_config_and_ignores_elapsed_capture_time(self):
        settings = replace(CONFIG, discovery=replace(CONFIG.discovery, scan_interval=60),
                           capture=replace(CONFIG.capture, duration_seconds=30))
        scan = database.save_scan(LOCAL_IP, 1, [], [], scheduled_interval_seconds=15)
        capture = save_traffic_capture(
            LOCAL_IP, TrafficStats(duration=1), scheduled_duration_seconds=120,
        )
        now = datetime.now(timezone.utc)
        with patch("readiness.CONFIG", settings), TestClient(app) as client:
            stale_active = telemetry_status(uptime=100, now=now + timedelta(seconds=90))
            self.assertEqual(stale_active["active"]["state"], "stale")
            self.assertEqual(stale_active["passive"]["state"], "fresh")
            self.assertEqual(telemetry_status(uptime=300, now=now + timedelta(seconds=300))
                             ["passive"]["state"], "stale")
            self.assertNotIn("scheduled_interval_seconds", client.get(f"/api/scans/{scan}").json())
            self.assertNotIn("scheduled_duration_seconds", client.get(f"/api/traffic/{capture}").json())

    def test_legacy_migration_keeps_alert_references_and_uses_configuration(self):
        scan = database.save_scan(LOCAL_IP, 1, [], [])
        capture = save_traffic_capture(LOCAL_IP, TrafficStats(duration=1))
        alert = create_alert("LEGACY", "low", LOCAL_IP, "Legacy evidence", capture_id=capture)
        acknowledge_alert(alert)
        original = get_alerts()
        with closing(database.get_connection()) as connection, connection:
            connection.execute("ALTER TABLE scans DROP COLUMN scheduled_interval_seconds")
            connection.execute("ALTER TABLE traffic_captures DROP COLUMN scheduled_duration_seconds")
        with TestClient(app):
            self.assertEqual(self.query("SELECT id, scheduled_interval_seconds FROM scans"), [(scan, None)])
            self.assertEqual(self.query("SELECT id, scheduled_duration_seconds FROM traffic_captures"),
                             [(capture, None)])
            self.assertEqual(get_alerts(), original)
            self.assertEqual(self.query("PRAGMA foreign_key_check"), [])
            now = datetime.now(timezone.utc)
            status = telemetry_status(uptime=100, now=now + timedelta(seconds=90))
            self.assertEqual(status["active"]["state"], "fresh")
            self.assertEqual(status["passive"]["state"], "stale")

    def test_status_distinguishes_startup_freshness_and_missing_data(self):
        with TestClient(app) as client:
            self.assertEqual(client.get("/api/live").json(), {"status": "alive"})
            self.assertEqual(client.get("/api/ready").status_code, 200)
            self.assertEqual(client.get("/api/health").json()["status"], "healthy")
            status = client.get("/api/status").json()
            self.assertEqual(status["readiness"], "ready")
            self.assertEqual(status["active"]["state"], "starting")
            self.assertEqual(status["passive"]["state"], "starting")
            database.save_scan(LOCAL_IP, 1, [], [])
            now = datetime.now(timezone.utc)
            late = telemetry_status(uptime=200, now=now)
            self.assertEqual(late["active"]["state"], "fresh")
            self.assertEqual(late["passive"]["state"], "unavailable")
            save_traffic_capture(LOCAL_IP, TrafficStats(duration=30))
            later = telemetry_status(uptime=100, now=now + timedelta(seconds=90))
            self.assertEqual(later["active"]["state"], "fresh")
            self.assertEqual(later["passive"]["state"], "stale")

    def test_empty_and_missing_databases_are_not_ready_or_created(self):
        with TestClient(app) as client, TemporaryDirectory() as directory:
            path = Path(directory) / "empty.db"
            with patch.object(database, "DB_PATH", path):
                self.assertEqual(client.get("/api/ready").status_code, 503)
                self.assertFalse(path.exists())
                with closing(sqlite3.connect(path)):
                    pass
                self.assertEqual(client.get("/api/live").status_code, 200)
                status = client.get("/api/status").json()
                self.assertEqual(status["readiness"], "unavailable")
                self.assertEqual(status["active"]["state"], "unavailable")

    def test_wal_reader_remains_ready_and_blocked_writer_can_recover(self):
        database.configure_database()
        short_timeout = replace(CONFIG, service=replace(CONFIG.service, database_timeout_seconds=0.02))
        with closing(database.get_connection()) as writer:
            writer.execute("BEGIN IMMEDIATE")
            with patch.object(database, "CONFIG", short_timeout):
                self.assertEqual(telemetry_status(uptime=0)["readiness"], "ready")
                with self.assertRaises(sqlite3.OperationalError) as error:
                    database.save_scan(LOCAL_IP, 1, [], [])
            self.assertEqual(error.exception.sqlite_errorcode & 0xff, sqlite3.SQLITE_BUSY)
            writer.rollback()
        database.save_scan(LOCAL_IP, 1, [], [])
        self.assertEqual(self.query("SELECT COUNT(*) FROM scans"), [(1,)])

    def test_storage_startup_failure_keeps_liveness_available(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "unavailable.db"
            with (
                patch.object(database, "DB_PATH", path),
                patch("api.initialize_database", side_effect=PermissionError("synthetic")),
                self.assertLogs("api", "ERROR"),
                TestClient(app) as client,
            ):
                self.assertEqual(client.get("/api/live").status_code, 200)
                self.assertEqual(client.get("/api/ready").status_code, 503)
                self.assertFalse(path.exists())
