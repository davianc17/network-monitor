import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from unittest.mock import patch

from alerts import acknowledge_alert, get_alerts
from capture import TrafficStats
from database import get_connection, save_scan
from detection import evaluate_scan
from device import Device
from models import PingResult
from traffic_database import save_traffic_capture
from traffic_detection import calculate_threshold, evaluate_traffic, get_baseline, get_capture_metrics

from db_support import DatabaseTestCase, HOST_IP, HOST_MAC, LOCAL_IP, OTHER_IP


class ActiveDetectionTests(DatabaseTestCase):
    def observe(self, *pings, devices=(), gateway=None, local_ip=LOCAL_IP):
        scan_id = save_scan(local_ip, 1, pings, devices)
        evaluate_scan(scan_id, local_ip, pings, devices, gateway)
        return scan_id

    def test_latency_confirms_and_recovers_on_consecutive_scans(self):
        high = PingResult(HOST_IP, True, 150)
        normal = PingResult(HOST_IP, True, 20)
        self.observe(high)
        self.observe(high)
        self.assertEqual(get_alerts(open_only=True), [])
        self.observe(normal)
        self.observe(high)
        self.observe(high)
        self.assertEqual(get_alerts(open_only=True), [])
        confirmed_at = self.observe(high)

        alert, = get_alerts(open_only=True)
        self.assertEqual((alert["rule"], alert["subject"]), ("HIGH_LATENCY", f"{LOCAL_IP}:{HOST_IP}"))
        self.assertEqual((alert["scan_id"], alert["current_value"], alert["threshold"]), (confirmed_at, 150, 150))
        evaluate_scan(confirmed_at, LOCAL_IP, [high], [], None)
        self.assertEqual(get_alerts()[0]["occurrences"], 1)
        self.observe(normal)
        self.assertEqual(get_alerts(open_only=True)[0]["id"], alert["id"])
        self.observe(normal)
        resolved, = get_alerts()
        self.assertEqual((resolved["id"], resolved["status"]), (alert["id"], "resolved"))
        self.assertIsNotNone(resolved["resolved_at"])

    def test_host_and_gateway_reachability_scope_and_recovery(self):
        gateway = "192.0.2.254"
        unknown = "192.0.2.11"
        self.observe(PingResult(HOST_IP, True, 4))
        offline = [PingResult(ip, False) for ip in (HOST_IP, gateway, unknown)]
        self.observe(*offline, gateway=gateway)
        self.observe(*offline, gateway=gateway, local_ip=OTHER_IP)
        self.observe(*offline, gateway=gateway)
        self.assertEqual(get_alerts(open_only=True), [])
        self.observe(*offline, gateway=gateway)
        alerts = {alert["rule"]: alert for alert in get_alerts(open_only=True)}
        self.assertEqual(set(alerts), {"HOST_UNRESPONSIVE", "GATEWAY_UNRESPONSIVE"})
        self.assertEqual(alerts["HOST_UNRESPONSIVE"]["subject"], f"{LOCAL_IP}:{HOST_IP}")
        self.assertEqual(alerts["GATEWAY_UNRESPONSIVE"]["severity"], "high")
        online = [PingResult(ip, True, 4) for ip in (HOST_IP, gateway)]
        self.observe(*online, gateway=gateway)
        self.assertEqual(len(get_alerts(open_only=True)), 2)
        self.observe(*online, gateway=gateway)
        self.assertEqual(get_alerts(open_only=True), [])

    def test_missing_observation_breaks_latency_streak(self):
        high = PingResult(HOST_IP, True, 200)
        self.observe(high)
        self.observe(high)
        self.observe()
        self.observe(high)
        self.assertEqual(get_alerts(), [])

    def test_historical_replay_cannot_change_live_latency_alerts(self):
        high = PingResult(HOST_IP, True, 200)
        normal = PingResult(HOST_IP, True, 10)
        self.observe(normal)
        previous_normal = self.observe(normal)
        for _ in range(3):
            previous_high = self.observe(high)

        opened = get_alerts(open_only=True)
        self.assertEqual(len(opened), 1)
        evaluate_scan(previous_normal, LOCAL_IP, [normal], [], None)
        self.assertEqual(get_alerts(open_only=True), opened)

        self.observe(normal)
        self.observe(normal)
        evaluate_scan(previous_high, LOCAL_IP, [high], [], None)
        self.assertEqual(get_alerts(open_only=True), [])
        self.assertEqual(len(get_alerts()), 1)

    def test_device_change_uses_prior_observations_within_scope(self):
        self.observe(devices=[Device(HOST_IP, HOST_MAC)])
        self.assertEqual(get_alerts(), [])
        self.observe(devices=[Device(HOST_IP, "02:00:00:00:00:11")], local_ip=OTHER_IP)
        changed = self.observe(devices=[Device(HOST_IP, "02:00:00:00:00:11")])
        alerts = get_alerts()
        self.assertEqual({alert["rule"] for alert in alerts}, {"NEW_DEVICE", "MAC_CHANGED"})
        self.assertTrue(all(alert["scan_id"] == changed and alert["status"] == "resolved" for alert in alerts))

    def test_replaying_device_change_does_not_duplicate_resolved_alerts(self):
        self.observe(devices=[Device(HOST_IP, HOST_MAC)])
        devices = [Device(HOST_IP, "02:00:00:00:00:11")]
        scan = self.observe(devices=devices)
        self.assertTrue(acknowledge_alert(get_alerts()[0]["id"]))
        initial = get_alerts()
        evaluate_scan(scan, LOCAL_IP, [], devices, None)
        self.assertEqual(get_alerts(), initial)

    def test_concurrent_replay_records_one_event_per_rule_and_scan(self):
        self.observe(devices=[Device(HOST_IP, HOST_MAC)])
        devices = [Device(HOST_IP, "02:00:00:00:00:11")]
        scan = save_scan(LOCAL_IP, 1, [], devices)

        def evaluate(_):
            evaluate_scan(scan, LOCAL_IP, [], devices, None)

        with ThreadPoolExecutor(max_workers=4) as executor:
            list(executor.map(evaluate, range(8)))

        alerts = get_alerts()
        self.assertEqual(len(alerts), 2)
        self.assertTrue(all(alert["scan_id"] == scan for alert in alerts))

        later = self.observe(devices=[Device(HOST_IP, HOST_MAC)])
        self.assertEqual(
            {alert["scan_id"] for alert in get_alerts() if alert["rule"] == "MAC_CHANGED"},
            {scan, later},
        )


class PassiveDetectionTests(DatabaseTestCase):
    def save(self, packets=300, *, duration=30, local_ip=LOCAL_IP):
        return save_traffic_capture(local_ip, TrafficStats(packets=packets, duration=duration))

    def test_threshold_selects_floor_median_or_scaled_mad(self):
        for samples, minimum, expected in (
            ([1, 1, 1], 10, (1, 0, 10)),
            ([5, 5, 5], 10, (5, 0, 15)),
            ([0, 5, 10], 10, (5, 5, 5 + 6 * 1.4826 * 5)),
        ):
            with self.subTest(samples=samples):
                median, mad, threshold = calculate_threshold(samples, minimum)
                self.assertEqual((median, mad), expected[:2])
                self.assertAlmostEqual(threshold, expected[2])

    def test_baseline_filters_scope_duration_and_future_and_caps_sample_count(self):
        compatible = [self.save() for _ in range(32)]
        self.save(local_ip=OTHER_IP)
        self.save(duration=15)
        current = self.save()
        self.save()
        with closing(get_connection()) as connection:
            connection.row_factory = sqlite3.Row
            baseline = get_baseline(connection, get_capture_metrics(connection, current))
        self.assertEqual([row["id"] for row in baseline], compatible[-30:][::-1])

    def test_warmup_confirmation_idempotency_and_recovery(self):
        for _ in range(9):
            self.save()
        self.assertEqual(evaluate_traffic(self.save()), [])
        self.assertEqual(evaluate_traffic(self.save(6000)), [])
        confirmed = self.save(6000)
        detection, = evaluate_traffic(confirmed)
        self.assertEqual((detection["rule"], detection["current_value"]), ("PACKET_RATE_SPIKE", 200))
        self.assertEqual(detection["baseline_samples"], 11)
        evaluate_traffic(confirmed)
        alert, = get_alerts(open_only=True, source="passive")
        self.assertEqual((alert["id"], alert["occurrences"]), (detection["alert_id"], 1))
        for _ in range(2):
            evaluate_traffic(self.save())
            self.assertEqual(len(get_alerts(open_only=True)), 1)
        evaluate_traffic(self.save())
        alert, = get_alerts()
        self.assertEqual(alert["status"], "resolved")
        with self.assertRaisesRegex(ValueError, "Only the latest"):
            evaluate_traffic(confirmed)

    def test_incompatible_capture_breaks_confirmation_streak(self):
        for _ in range(10):
            self.save()
        evaluate_traffic(self.save(6000))
        evaluate_traffic(self.save(6000, duration=15))
        self.assertEqual(evaluate_traffic(self.save(6000)), [])
        self.assertEqual(len(evaluate_traffic(self.save(6000))), 1)

    def test_latest_capture_check_and_alert_decision_exclude_concurrent_writes(self):
        for _ in range(10):
            self.save()
        self.save(6000)
        capture_id = self.save(6000)
        from traffic_detection import get_open_rules

        with closing(get_connection(timeout=0)) as competing_writer:
            def check_lock(connection, subject):
                with self.assertRaises(sqlite3.OperationalError) as error:
                    competing_writer.execute("BEGIN IMMEDIATE")
                self.assertEqual(error.exception.sqlite_errorcode, sqlite3.SQLITE_BUSY)
                return get_open_rules(connection, subject)

            with patch("traffic_detection.get_open_rules", side_effect=check_lock):
                detection, = evaluate_traffic(capture_id)

            with competing_writer:
                competing_writer.execute("BEGIN IMMEDIATE")
        self.assertEqual(get_alerts()[0]["id"], detection["alert_id"])

    def test_each_passive_rule_reports_expected_rate_and_unit(self):
        for _ in range(10):
            self.save()
        high = TrafficStats(
            duration=30, packets=6_000, total_bytes=9_000_000, outbound_bytes=4_500_000,
        )
        high.flows.update({(LOCAL_IP, HOST_IP, port, 443, "TCP"): 60_000 for port in range(100, 250)})
        first = save_traffic_capture(LOCAL_IP, high)
        self.assertEqual(evaluate_traffic(first), [])
        second = save_traffic_capture(LOCAL_IP, high)
        by_rule = {item["rule"]: item for item in evaluate_traffic(second)}
        expected = {
            "BANDWIDTH_SPIKE": (2.4, 1.0, "Mbps"),
            "OUTBOUND_VOLUME_SPIKE": (1.2, 0.5, "Mbps"),
            "PACKET_RATE_SPIKE": (200, 100, "packets/sec"),
            "FLOW_COUNT_SPIKE": (5, 2, "flows/sec"),
        }
        self.assertEqual(set(by_rule), set(expected))
        for rule, (value, threshold, unit) in expected.items():
            with self.subTest(rule=rule):
                self.assertAlmostEqual(by_rule[rule]["current_value"], value)
                self.assertEqual((by_rule[rule]["threshold"], by_rule[rule]["unit"]), (threshold, unit))
