import io
import sys
import unittest
from contextlib import redirect_stderr
from dataclasses import replace
from unittest.mock import patch

import main
from config import AppConfig


class CliTests(unittest.TestCase):
    def test_rejects_invalid_flags_before_database_initialization(self):
        for flags in (
            ["--interval", "9"], ["--workers", "65"], ["--duration", "0"],
            ["--evaluate-capture", "0"], ["--capture", "--resolve-names"],
            ["--open-only"],
        ):
            with (
                self.subTest(flags=flags),
                patch.object(sys, "argv", ["main.py", *flags]),
                patch("main.initialize_database") as initialize,
                redirect_stderr(io.StringIO()),
            ):
                with self.assertRaises(SystemExit) as exit_status:
                    main.main()
                self.assertEqual(exit_status.exception.code, 2)
                initialize.assert_not_called()

    def test_service_uses_configured_defaults_and_explicit_cli_values(self):
        defaults = AppConfig()
        config = replace(
            defaults,
            discovery=replace(defaults.discovery, scan_interval=90, max_workers=16, resolve_names=True),
            capture=replace(defaults.capture, duration_seconds=45),
        )
        with (
            patch("main.CONFIG", config),
            patch("main.initialize_database"),
            patch("main.initialize_traffic_database"),
            patch("main.initialize_assets"),
            patch("main.initialize_alerts"),
            patch("main.logging.basicConfig"),
            patch("main.run_service") as start,
        ):
            with patch.object(sys, "argv", ["main.py", "--service"]):
                main.main()
            start.assert_called_once_with(
                scan_interval=90, max_workers=16, capture_duration=45, resolve_names=True
            )
            start.reset_mock()
            with patch.object(sys, "argv", ["main.py", "--service", "--duration", "60", "--no-resolve-names"]):
                main.main()
            start.assert_called_once_with(
                scan_interval=90, max_workers=16, capture_duration=60, resolve_names=False
            )
