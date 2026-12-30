from contextlib import redirect_stdout
from io import StringIO
from threading import Barrier
import unittest
from unittest.mock import patch

from models import PingResult
from scanner import ping_host, scan_network


class ScannerTests(unittest.TestCase):
    @patch("scanner.subprocess.run")
    def test_maps_windows_ping_output_to_results(self, run):
        host = "192.0.2.10"
        for output, expected in (
            ("Reply: time<1ms TTL=64", PingResult(host, True, 0.5)),
            ("Reply: time=36ms ttl=64", PingResult(host, True, 36)),
            ("Reply: TTL=64", PingResult(host, True)),
            ("Request timed out.", PingResult(host, False)),
        ):
            with self.subTest(output=output):
                run.return_value.stdout = output
                self.assertEqual(ping_host(host), expected)
                run.assert_called_with(
                    ["ping", "-n", "1", "-w", "1000", host], capture_output=True, text=True, timeout=6
                )

    def test_runs_probes_concurrently_and_returns_numeric_ip_order(self):
        ready = Barrier(2)

        def probe(host):
            ready.wait(timeout=5)
            return PingResult(host, host.endswith(".10"), 3 if host.endswith(".10") else None)

        with redirect_stdout(StringIO()) as output:
            results = scan_network(["192.0.2.10", "192.0.2.2"], max_workers=2, probe=probe)
        self.assertEqual(results, [PingResult("192.0.2.2", False), PingResult("192.0.2.10", True, 3)])
        self.assertIn("192.0.2.10", output.getvalue())
        self.assertNotIn("192.0.2.2", output.getvalue())

    def test_default_probe_and_empty_input(self):
        with patch("scanner.ping_host", return_value=PingResult("192.0.2.2", False)) as ping:
            self.assertEqual(scan_network([]), [])
            ping.assert_not_called()
            self.assertEqual(scan_network(["192.0.2.2"]), [ping.return_value])
            ping.assert_called_once_with("192.0.2.2")

    def test_worker_error_is_reported_to_caller(self):
        with patch("scanner.ping_host", side_effect=OSError("synthetic failure")):
            with self.assertRaisesRegex(OSError, "synthetic failure"):
                scan_network(["192.0.2.2"], max_workers=1)
