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

    def test_cli_dispatches_read_and_write_modes(self):
        init_patches = (
            patch("main.initialize_database"),
            patch("main.initialize_traffic_database"),
            patch("main.initialize_assets"),
            patch("main.initialize_alerts"),
            patch("main.logging.basicConfig"),
        )
        with (
            init_patches[0], init_patches[1], init_patches[2], init_patches[3], init_patches[4],
            patch("main.get_assets", return_value=[]),
            patch("main.get_alerts", return_value=[]),
            patch("main.get_traffic_history", return_value=[]),
            patch("main.get_capture_flows", return_value=[]),
            patch("main.label_asset", return_value=True) as label,
            patch("main.acknowledge_alert", return_value=True) as ack,
            patch("main.evaluate_traffic", return_value=[]) as eval_cap,
            patch("main.run_scan", return_value=[]) as scan,
            patch("sys.stdout", new_callable=io.StringIO),
        ):
            for argv in (
                ["main.py", "--assets"],
                ["main.py", "--alerts", "--open-only", "--source", "active"],
                ["main.py", "--traffic-history"],
                ["main.py", "--flows", "1"],
                ["main.py", "--label", "1", "Router"],
                ["main.py", "--acknowledge", "2"],
                ["main.py", "--evaluate-capture", "3"],
                ["main.py"],
            ):
                with self.subTest(argv=argv), patch.object(sys, "argv", argv):
                    main.main()
            label.assert_called_once_with(1, "Router")
            ack.assert_called_once_with(2)
            eval_cap.assert_called_once_with(3)
            scan.assert_called_once()

    def test_cli_capture_mode_saves_and_evaluates(self):
        fake_stats = object()
        with (
            patch("main.initialize_database"),
            patch("main.initialize_traffic_database"),
            patch("main.initialize_assets"),
            patch("main.initialize_alerts"),
            patch("main.logging.basicConfig"),
            patch("main.get_active_adapter", return_value={"ip": "192.0.2.1"}),
            patch("main.capture_traffic", return_value=fake_stats) as cap,
            patch("main.save_traffic_capture", return_value=7) as save,
            patch("main.evaluate_traffic", return_value=[]) as eval_cap,
            patch("main.display_traffic"),
            patch("main.display_detections"),
            patch("sys.stdout", new_callable=io.StringIO),
            patch.object(sys, "argv", ["main.py", "--capture", "--duration", "15"]),
        ):
            main.main()
        cap.assert_called_once_with(local_ip="192.0.2.1", duration=15)
        save.assert_called_once_with("192.0.2.1", fake_stats, scheduled_duration_seconds=15)
        eval_cap.assert_called_once_with(7)
