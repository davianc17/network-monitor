import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from config import AppConfig, load_config


ROOT = Path(__file__).resolve().parents[1]


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "settings.toml"

    def write(self, content):
        self.path.write_text(content, encoding="utf-8")

    def test_defaults_and_partial_settings(self):
        self.assertEqual(load_config(), AppConfig())
        self.write("""
            [discovery]
            scan_interval = 75
            [service]
            database_timeout_seconds = 7
            [api]
            allowed_origins = ["http://127.0.0.1:5173"]
        """)
        config = load_config(self.path)
        self.assertEqual(config.discovery.scan_interval, 75)
        self.assertEqual(config.discovery.max_workers, 32)
        self.assertEqual(config.capture.duration_seconds, 30)
        self.assertEqual(config.service.database_timeout_seconds, 7.0)
        self.assertIs(type(config.service.database_timeout_seconds), float)
        self.assertEqual(config.api.allowed_origins, ("http://127.0.0.1:5173",))

    def test_rejects_invalid_files_and_settings(self):
        with self.assertRaisesRegex(ValueError, "Invalid Network Monitor config"):
            load_config(self.path)
        for content in (
            "[discovery\n",
            "[unknown]",
            "capture = 1",
            "[capture]\nduraton_seconds = 30",
            "[capture]\nduration_seconds = true",
            "[capture]\nduration_seconds = 3601",
            "[discovery]\nmax_workers = 65",
            "[passive_detection]\nmin_baseline_captures = 31",
            "[passive_detection]\nmin_duration_ratio = 1.01",
            "[passive_detection]\nmad_multiplier = inf",
            "[service]\ndatabase_timeout_seconds = 0",
            '[api]\nhost = "0.0.0.0"',
            "[api]\nport = 65536",
            '[api]\nallowed_origins = ["*"]',
        ):
            with self.subTest(content=content):
                self.write(content)
                with self.assertRaisesRegex(ValueError, "Invalid Network Monitor config"):
                    load_config(self.path)

    def test_cli_service_settings_and_explicit_overrides(self):
        self.write("""
            [discovery]
            scan_interval = 75
            max_workers = 16
            resolve_names = true
            ping_timeout_ms = 700
            [capture]
            duration_seconds = 45
            [service]
            database_timeout_seconds = 7
            [api]
            port = 8081
            max_query_limit = 10
        """)
        environment = {**os.environ, "NETWORK_MONITOR_CONFIG": str(self.path)}
        result = subprocess.run(
            [sys.executable, "-B", "-c", """
import sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import run
sys.path.insert(0, "src")
import api
import database
import main
import scanner
from service import MonitoringService

assert "--interval" not in run.SERVICES[0][1]
assert run.API_URL == "http://127.0.0.1:8081"
assert api.scans.__defaults__[0].default == 10
assert MonitoringService().capture_duration == 45
with patch("scanner.subprocess.run") as ping:
    ping.return_value.stdout = "TTL=64 time=3ms"
    assert scanner.ping_host("192.0.2.2").latency_ms == 3
    assert ping.call_args.args[0] == ["ping", "-n", "1", "-w", "700", "192.0.2.2"]
with TemporaryDirectory() as temp, patch.object(database, "DB_PATH", Path(temp) / "test.db"):
    with closing(database.get_connection()) as connection:
        assert connection.execute("PRAGMA busy_timeout").fetchone()[0] == 7000
with patch.multiple(main, initialize_database=lambda: None,
                    initialize_traffic_database=lambda: None,
                    initialize_assets=lambda: None,
                    initialize_alerts=lambda: None), patch.object(main, "run_service") as start:
    sys.argv = ["main.py", "--service"]
    main.main()
    start.assert_called_once_with(scan_interval=75, capture_duration=45,
                                  max_workers=16, resolve_names=True)
    start.reset_mock()
    sys.argv = ["main.py", "--service", "--interval", "90", "--duration", "60",
                "--workers", "8", "--no-resolve-names"]
    main.main()
    start.assert_called_once_with(scan_interval=90, capture_duration=60,
                                  max_workers=8, resolve_names=False)
"""],
            cwd=ROOT, env=environment, capture_output=True, text=True, timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_invalid_toml_stops_cli_before_dispatch(self):
        self.write("[capture]\nduration_seconds = 3601\n")
        result = subprocess.run(
            [sys.executable, "-B", "src/main.py", "--help"],
            cwd=ROOT,
            env={**os.environ, "NETWORK_MONITOR_CONFIG": str(self.path)},
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("capture.duration_seconds must be between 1 and 3600", result.stderr)
        self.assertNotIn("usage:", result.stdout)
