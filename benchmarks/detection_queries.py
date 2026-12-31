"""Benchmark offline active and passive detection query performance on synthetic SQLite data."""

import argparse
import json
import platform
import sqlite3
import statistics
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

import database
from alerts import initialize_alerts
from assets import initialize_assets
from capture import CaptureAttribution, TrafficStats
from detection import evaluate_scan
from device import Device
from models import PingResult
from traffic_database import initialize_traffic_database, save_traffic_capture
from traffic_detection import compare_traffic_attribution, evaluate_traffic


LOCAL_IP = "192.0.2.1"
ADAPTER = "bench-adapter"


def populate_fixture(db_path: Path, hosts: int, scans: int, captures: int):
    with patch.object(database, "DB_PATH", db_path):
        database.initialize_database()
        database.configure_database()
        initialize_traffic_database()
        initialize_assets()
        initialize_alerts()

        last_scan_id = None
        last_results = []
        last_devices = []
        for s in range(scans):
            results = [
                PingResult(f"192.0.2.{h + 2}", True, 10.0 + (s % 5))
                for h in range(hosts)
            ]
            devices = [
                Device(
                    f"192.0.2.{h + 2}",
                    mac=f"02:00:00:00:{s % 2 if h == 0 else 0:02x}:{h + 2:02x}",
                    icmp_responsive=True,
                    arp_observed=True,
                )
                for h in range(hosts)
            ]
            last_scan_id = database.save_scan(LOCAL_IP, 1.0, results, devices)
            last_results = results
            last_devices = devices

        last_capture_id = None
        for _ in range(captures):
            stats = TrafficStats(
                duration=30.0,
                packets=100,
                total_bytes=10000,
                inbound_bytes=5000,
                outbound_bytes=5000,
            )
            stats.protocols["ICMP"] = 100
            stats.flows[("192.0.2.1", "192.0.2.2", 0, 0, "ICMP")] = 10000
            stats.attribution = CaptureAttribution(
                adapter_id=ADAPTER, packets=10, total_bytes=1000, outbound_bytes=500
            )
            stats.attribution.flows[("192.0.2.1", "192.0.2.2", 0, 0, "ICMP")] = 1000
            last_capture_id = save_traffic_capture(LOCAL_IP, stats)

    return last_scan_id, last_results, last_devices, last_capture_id


def benchmark(hosts: int, scans: int, captures: int, repeats: int):
    active_times = []
    passive_times = []
    compare_times = []

    with TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "bench.db"
        scan_id, results, devices, capture_id = populate_fixture(db_path, hosts, scans, captures)

        with patch.object(database, "DB_PATH", db_path):
            for run in range(repeats + 1):
                t0 = perf_counter()
                evaluate_scan(scan_id, LOCAL_IP, results, devices, gateway="192.0.2.254")
                t1 = perf_counter()
                evaluate_traffic(capture_id)
                t2 = perf_counter()
                compare_traffic_attribution(capture_id)
                t3 = perf_counter()

                if run > 0:
                    active_times.append((t1 - t0) * 1000)
                    passive_times.append((t2 - t1) * 1000)
                    compare_times.append((t3 - t2) * 1000)

        with closing(database.get_connection(read_only=True, path=db_path)) as conn:
            integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]

    return {
        "environment": {
            "os": f"{platform.system()} {platform.release()}",
            "python": platform.python_version(),
            "sqlite": sqlite3.sqlite_version,
        },
        "dataset": {"hosts": hosts, "scans": scans, "captures": captures},
        "measured_runs": repeats,
        "warmup_runs": 1,
        "integrity": integrity,
        "active_evaluate_ms": {
            "median": round(statistics.median(active_times), 3),
            "min": round(min(active_times), 3),
            "max": round(max(active_times), 3),
        },
        "passive_evaluate_ms": {
            "median": round(statistics.median(passive_times), 3),
            "min": round(min(passive_times), 3),
            "max": round(max(passive_times), 3),
        },
        "attribution_compare_ms": {
            "median": round(statistics.median(compare_times), 3),
            "min": round(min(compare_times), 3),
            "max": round(max(compare_times), 3),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hosts", type=int, default=32)
    parser.add_argument("--scans", type=int, default=20)
    parser.add_argument("--captures", type=int, default=40)
    parser.add_argument("--repeats", type=int, default=7)
    args = parser.parse_args()
    print(json.dumps(benchmark(args.hosts, args.scans, args.captures, args.repeats), indent=2))


if __name__ == "__main__":
    main()
