"""Run release smoke checks with synthetic observations and a new SQLite file."""

import argparse
import json
from contextlib import closing
from pathlib import Path
from threading import Event, Timer
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient
from scapy.layers.inet import ICMP, IP
from scapy.layers.l2 import Ether

import database
import service
from alerts import get_alerts
from api import app
from capture import TrafficStats
from config import CONFIG
from detection import evaluate_scan
from device import Device
from models import PingResult
from traffic_database import save_traffic_capture
from traffic_detection import evaluate_traffic


SOURCE = "192.0.2.1"
TARGET = "192.0.2.2"
LOCAL_MAC = "02:00:00:00:00:01"
REMOTE_MAC = "02:00:00:00:00:02"
ADAPTER = "offline-smoke"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def isolated_path(path):
    path = Path(path).resolve()
    if path == database.DB_PATH.resolve() or path.is_relative_to(database.DEFAULT_DB_PATH.resolve().parent):
        raise ValueError("Choose a new smoke database outside the production data directory.")
    # Exclusive creation also rejects pre-existing aliases and unrelated databases.
    with path.open("xb"):
        pass
    return path


def verify_active_lifecycle():
    settings = CONFIG.active_detection
    require(settings.detect_high_latency, "Use settings with high-latency detection enabled.")

    def observe(latency):
        pings = [PingResult(TARGET, True, latency)]
        devices = [Device(TARGET, REMOTE_MAC, icmp_responsive=True)]
        scan_id = database.save_scan(SOURCE, 1, pings, devices)
        evaluate_scan(scan_id, SOURCE, pings, devices, gateway=None)

    for _ in range(settings.latency_confirmation_scans - 1):
        observe(settings.latency_threshold_ms + 1)
        require(not get_alerts(open_only=True, source="active"), "Active alert opened early.")
    observe(settings.latency_threshold_ms + 1)
    require(any(row["rule"] == "HIGH_LATENCY" for row in get_alerts(open_only=True)),
            "Active latency alert did not confirm.")
    for _ in range(settings.latency_recovery_scans):
        observe(0)
    require(not get_alerts(open_only=True, source="active"), "Active alert did not recover.")


def verify_passive_lifecycle(client):
    settings = CONFIG.passive_detection
    require(settings.detect_packet_rate_spikes, "Use settings with packet-rate detection enabled.")
    duration = CONFIG.capture.duration_seconds

    def observe(packets):
        stats = TrafficStats(duration=duration, packets=packets,
                             total_bytes=packets * 74, outbound_bytes=packets * 74)
        stats.protocols["ICMP"] = packets
        capture_id = save_traffic_capture(SOURCE, stats)
        return capture_id, evaluate_traffic(capture_id)

    for _ in range(settings.min_baseline_captures):
        observe(1)
    burst = int(max(1, settings.min_packet_rate, settings.spike_multiplier / duration) * duration * 2) + 1
    for _ in range(settings.confirmation_captures - 1):
        observe(burst)
        require(not get_alerts(open_only=True, source="passive"), "Passive alert opened early.")
    capture, detections = observe(burst)
    packet_alert = next((item for item in detections if item["rule"] == "PACKET_RATE_SPIKE"), None)
    require(packet_alert is not None, "Packet-rate alert did not confirm. Use the built-in settings.")
    url = f"/api/alerts/{packet_alert['alert_id']}"
    reply = client.patch(url + "/acknowledge")
    reply.raise_for_status()
    acknowledged = reply.json()
    require(acknowledged["acknowledged_at"], "Acknowledgment was not saved.")
    evaluate_traffic(capture)
    require(client.get(url).json() == acknowledged, "Replay mutated the alert.")
    for _ in range(settings.recovery_captures):
        observe(1)
    resolved = client.get(url).json()
    require(resolved["status"] == "resolved" and resolved["acknowledged_at"] == acknowledged["acknowledged_at"],
            "Recovery did not preserve acknowledgment.")


def verify_service():
    monitor = service.MonitoringService(scan_interval=75, capture_duration=45)
    scan_finished = Event()
    comparisons = []
    adapter = {"ip": SOURCE, "subnet mask": "255.255.255.252"}
    interface = SimpleNamespace(mac=LOCAL_MAC, network_name=ADAPTER, description="Synthetic")
    original_scan = service.run_scan
    original_compare = service.compare_traffic_attribution

    def scan(**kwargs):
        original_scan(**kwargs)
        scan_finished.set()

    def sniff(*, prn, **_):
        require(scan_finished.wait(5), "Synthetic active worker did not finish.")
        token = monitor.probe_registry.register(ADAPTER, SOURCE, TARGET, 10)
        for payload in (token, b"ordinary echo"):
            packet = Ether(src=LOCAL_MAC, dst=REMOTE_MAC) / IP(src=SOURCE, dst=TARGET) / ICMP() / payload
            prn(Ether(bytes(packet)))

    def compare(capture_id):
        comparisons.append(original_compare(capture_id))
        monitor.stop_event.set()

    deadline = Timer(10, monitor.stop_event.set)
    deadline.daemon = True
    with (
        patch("service.WindowsEchoSender"),
        patch("service.get_active_adapter", return_value=adapter),
        patch("service.get_capture_interface", return_value=interface),
        patch("service.run_scan", side_effect=scan),
        patch("monitor.get_active_adapter", return_value=adapter),
        patch("monitor.scan_network", return_value=[PingResult(TARGET, True, 1)]),
        patch("monitor.discover_devices", return_value=[Device(TARGET, REMOTE_MAC)]),
        patch("monitor.enrich_devices", side_effect=lambda devices, _: devices),
        patch("monitor.enrich_hostnames", side_effect=lambda devices: devices),
        patch("capture.get_capture_interface", return_value=interface),
        patch("capture.sniff", side_effect=sniff),
        patch("capture.time", SimpleNamespace(monotonic=iter((0, monitor.capture_duration)).__next__)),
        patch("service.compare_traffic_attribution", side_effect=compare),
    ):
        deadline.start()
        try:
            monitor.run()
        finally:
            deadline.cancel()
            deadline.join()
    require(len(comparisons) == 1 and not any(worker.is_alive() for worker in monitor.threads),
            "Synthetic monitoring did not complete and shut down.")
    raw = comparisons[0]["raw_metrics"]
    adjusted = comparisons[0]["adjusted_metrics"]
    require(raw["packet_rate"] == 2 / monitor.capture_duration
            and adjusted["packet_rate"] == 1 / monitor.capture_duration
            and raw["flow_rate"] == adjusted["flow_rate"],
            "Raw counters or mixed-flow attribution changed.")


def smoke(path):
    path = isolated_path(path)
    with patch.object(database, "DB_PATH", path):
        with TestClient(app) as client:
            for endpoint in ("/api/live", "/api/health", "/api/ready"):
                client.get(endpoint).raise_for_status()
            verify_active_lifecycle()
            verify_passive_lifecycle(client)
            verify_service()
            status = client.get("/api/status").json()
            require(status["active"]["state"] == status["passive"]["state"] == "fresh",
                    "Expected fresh active and passive telemetry.")
            for endpoint in ("/api/overview", "/api/assets", "/api/scans", "/api/traffic", "/api/alerts"):
                client.get(endpoint).raise_for_status()
            require(client.get("/api/traffic").json()[0]["packets"] == 2, "Raw API count changed.")
        with closing(database.get_connection(read_only=True)) as connection:
            require(connection.execute("PRAGMA integrity_check").fetchone() == ("ok",), "Integrity check failed.")
            require(not connection.execute("PRAGMA foreign_key_check").fetchall(), "Foreign key check failed.")
            require(connection.execute(
                "SELECT scheduled_interval_seconds FROM scans ORDER BY id DESC LIMIT 1"
            ).fetchone() == (75,), "Active cadence was not recorded.")
            require(connection.execute(
                "SELECT scheduled_duration_seconds FROM traffic_captures ORDER BY id DESC LIMIT 1"
            ).fetchone() == (45,), "Passive cadence was not recorded.")
    return {"result": "passed", "mode": "offline", "raw_packets": 2, "matched_packets": 1}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True, help="New isolated database path")
    args = parser.parse_args()
    try:
        print(json.dumps(smoke(args.database)))
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"Offline smoke failed: {error}\n")


if __name__ == "__main__":
    main()
