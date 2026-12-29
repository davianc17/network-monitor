import unittest
from threading import Event
from unittest.mock import Mock, patch

from capture import CaptureAttribution, TrafficStats, capture_traffic
from probe_attribution import ProbeRegistry, TOKEN_SIZE
from service import MonitoringService

from packet_support import ADAPTER, SOURCE, TARGET, echo


class ServiceCaptureTests(unittest.TestCase):
    def test_service_starts_and_joins_both_workers_after_tagged_backend_fails(self):
        monitor = MonitoringService()
        active_started = Event()
        passive_started = Event()

        def worker(started):
            started.set()
            monitor.stop_event.wait(timeout=5)

        with (
            patch("service.configure_database") as configure,
            patch("service.WindowsEchoSender", side_effect=OSError("synthetic backend failure")),
            patch.object(monitor, "active_worker", side_effect=lambda: worker(active_started)),
            patch.object(monitor, "passive_worker", side_effect=lambda: worker(passive_started)),
            self.assertLogs("service", "WARNING"),
        ):
            try:
                monitor.start()
                self.assertTrue(active_started.wait(timeout=5))
                self.assertTrue(passive_started.wait(timeout=5))
                self.assertTrue(monitor.attribution_failed.is_set())
                with self.assertRaisesRegex(RuntimeError, "already running"):
                    monitor.start()
            finally:
                monitor.stop()
        configure.assert_called_once_with()
        self.assertFalse(any(thread.is_alive() for thread in monitor.threads))

    def test_capture_callback_preserves_packets_and_matches_only_tagged_echo(self):
        registry = ProbeRegistry()
        token = registry.register(ADAPTER, SOURCE, TARGET, 2)
        tagged = echo(token)
        ordinary = echo(b"o" * TOKEN_SIZE)
        interface = Mock(mac=tagged.src, network_name=ADAPTER, description="Synthetic adapter")
        with patch("capture.get_capture_interface", return_value=interface), patch("capture.sniff") as sniff:
            sniff.side_effect = lambda **kwargs: [kwargs["prn"](packet) for packet in (tagged, ordinary)]
            stats = capture_traffic(SOURCE, registry=registry)
        self.assertEqual((stats.packets, stats.protocols["ICMP"]), (2, 2))
        self.assertEqual(stats.outbound_bytes, len(tagged) + len(ordinary))
        self.assertEqual((stats.attribution.packets, stats.attribution.outbound_bytes), (1, len(tagged)))
        self.assertEqual(len(stats.flows), 1)
        self.assertEqual(list(stats.attribution.flows.values()), [len(tagged)])

    def test_failure_during_capture_saves_and_evaluates_raw_data(self):
        monitor = MonitoringService()
        stats = TrafficStats(packets=2, attribution=CaptureAttribution(ADAPTER))

        def fail_during_capture(**kwargs):
            self.assertIs(kwargs["registry"], monitor.probe_registry)
            monitor.attribution_failed.set()
            monitor.stop_event.set()
            return stats

        with (
            patch("service.get_active_adapter", return_value={"ip": SOURCE}),
            patch("service.capture_traffic", side_effect=fail_during_capture),
            patch("service.save_traffic_capture", return_value=1) as save,
            patch("service.evaluate_traffic", return_value=[]) as evaluate,
            patch("service.compare_traffic_attribution") as compare,
        ):
            monitor.passive_worker()
        self.assertIsNone(stats.attribution)
        self.assertEqual(stats.packets, 2)
        save.assert_called_once_with(SOURCE, stats)
        evaluate.assert_called_once_with(1)
        compare.assert_not_called()

    def test_service_keeps_raw_evaluation_before_comparison(self):
        monitor = MonitoringService()
        stats = TrafficStats(duration=30, attribution=CaptureAttribution(ADAPTER))
        calls = Mock()
        calls.evaluate.return_value = []

        def finish_capture(**kwargs):
            monitor.stop_event.set()
            return stats

        with (
            patch("service.get_active_adapter", return_value={"ip": SOURCE}),
            patch("service.capture_traffic", side_effect=finish_capture),
            patch("service.save_traffic_capture", return_value=17),
            patch("service.evaluate_traffic", calls.evaluate),
            patch("service.compare_traffic_attribution", calls.compare),
        ):
            monitor.passive_worker()
        self.assertEqual([call[0] for call in calls.mock_calls], ["evaluate", "compare"])
        calls.evaluate.assert_called_once_with(17)
        calls.compare.assert_called_once_with(17)
