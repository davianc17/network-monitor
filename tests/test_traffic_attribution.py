import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import Mock, patch

from capture import CaptureAttribution, TrafficStats, process_packet
from config import CONFIG
from service import MonitoringService
from traffic_database import get_traffic_history, initialize_traffic_database
from traffic_database import save_traffic_capture
from traffic_detection import compare_traffic_attribution
from test_probe_attribution import ADAPTER, SOURCE, TARGET, echo


LOCAL_MAC = "02:00:00:00:00:01"


class TrafficAttributionTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(directory) / "test.db"
        self.enterContext(patch("database.DB_PATH", self.path))
        # Model the pre-attribution capture schema and a historical row.
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.executescript("""
                CREATE TABLE traffic_captures (
                    id INTEGER PRIMARY KEY,
                    timestamp TEXT NOT NULL,
                    local_ip TEXT NOT NULL,
                    duration_seconds REAL NOT NULL,
                    packets INTEGER NOT NULL,
                    total_bytes INTEGER NOT NULL,
                    inbound_bytes INTEGER NOT NULL,
                    outbound_bytes INTEGER NOT NULL,
                    other_bytes INTEGER NOT NULL
                );
                INSERT INTO traffic_captures VALUES (
                    1, '2026-12-29T00:00:00+00:00', '192.0.2.1',
                    30, 1, 74, 0, 74, 0
                );
            """)
        self.legacy_id = 1
        initialize_traffic_database()

    def _save(self, *, attributed=True, adapter=ADAPTER, mixed=False, matched=True):
        stats = TrafficStats(duration=30)
        if attributed:
            stats.attribution = CaptureAttribution(adapter)
        process_packet(echo(b"x" * 32), stats, LOCAL_MAC, matched=attributed and matched)
        if mixed:
            process_packet(echo(b"ordinary ping"), stats, LOCAL_MAC)
        return save_traffic_capture(SOURCE, stats)

    def test_preserves_raw_aggregates_and_keeps_mixed_flow(self):
        capture_id = self._save(mixed=True)
        history = get_traffic_history()
        self.assertEqual(history[0]["packets"], 2)
        self.assertEqual(history[-1]["id"], self.legacy_id)
        self.assertIsNone(compare_traffic_attribution(self.legacy_id))
        comparison = compare_traffic_attribution(capture_id)
        self.assertAlmostEqual(comparison["raw_metrics"]["packet_rate"], 2 / 30)
        self.assertAlmostEqual(comparison["adjusted_metrics"]["packet_rate"], 1 / 30)
        self.assertAlmostEqual(comparison["adjusted_metrics"]["flow_rate"], 1 / 30)
        self.assertLess(
            comparison["adjusted_metrics"]["outbound"],
            comparison["raw_metrics"]["outbound"],
        )

    def test_adjusted_baseline_uses_only_preceding_comparable_attribution(self):
        minimum = CONFIG.passive_detection.min_baseline_captures
        for _ in range(minimum - 1):
            self._save()
        self._save(adapter="other-adapter")
        self._save(attributed=False)
        current = self._save(matched=False)
        comparison = compare_traffic_attribution(current)
        self.assertIsNotNone(comparison["raw_evaluations"])
        self.assertIsNone(comparison["adjusted_evaluations"])
        self.assertEqual(comparison["raw_metrics"], comparison["adjusted_metrics"])

        next_id = self._save()
        comparison = compare_traffic_attribution(next_id)
        self.assertEqual(comparison["adjusted_metrics"]["flow_rate"], 0)
        for rule in comparison["adjusted_evaluations"].values():
            self.assertEqual(rule["baseline_samples"], minimum)
            self.assertEqual(rule["baseline_value"], 0)

    def test_attribution_write_failure_rolls_back_raw_capture(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("""
                CREATE TRIGGER reject_attribution BEFORE INSERT ON traffic_attribution
                BEGIN SELECT RAISE(ABORT, 'test write failure'); END;
            """)
        with self.assertRaises(sqlite3.IntegrityError):
            self._save()
        self.assertEqual([row["id"] for row in get_traffic_history()], [self.legacy_id])

    def test_service_falls_back_to_existing_ping(self):
        service = MonitoringService()
        service.probe_sender = Mock()
        service.probe_sender.send.side_effect = OSError("test backend unavailable")
        with patch("service.get_capture_interface", return_value=Mock(network_name=ADAPTER)):
            probe = service.probe_for_adapter(SOURCE)
        with patch("service.ping_host") as fallback, self.assertLogs("service", "WARNING"):
            self.assertIs(probe(TARGET), fallback.return_value)
            self.assertIs(probe(TARGET), fallback.return_value)
        self.assertTrue(service.attribution_failed.is_set())
        self.assertEqual(service.probe_sender.send.call_count, 1)
