"""Preview telemetry retention without changing any database rows."""

import argparse
import json
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timedelta, timezone

from config import CONFIG
from database import get_connection


def scan_protections(connection):
    reasons = defaultdict(set)
    for reason, statement in (
        ("alert_evidence", "SELECT scan_id FROM alerts WHERE scan_id IS NOT NULL"),
        ("asset_reference", "SELECT last_scan_id FROM assets"),
        ("known_device", """
            SELECT MIN(d.scan_id) FROM device_observations d JOIN scans s ON s.id = d.scan_id
            WHERE d.mac_address IS NOT NULL AND d.mac_address != ''
            GROUP BY s.local_ip, LOWER(d.mac_address)
        """),
        ("last_mac", """
            SELECT DISTINCT scan_id FROM (
                SELECT d.scan_id, DENSE_RANK() OVER (
                    PARTITION BY s.local_ip, d.ip_address ORDER BY d.scan_id DESC
                ) AS position
                FROM device_observations d JOIN scans s ON s.id = d.scan_id
                WHERE d.mac_address IS NOT NULL AND d.mac_address != ''
            ) WHERE position <= 2
        """),
        ("previously_responsive", """
            SELECT MIN(p.scan_id) FROM ping_observations p JOIN scans s ON s.id = p.scan_id
            WHERE p.responsive = 1 GROUP BY s.local_ip, p.ip_address
        """),
    ):
        for record_id, in connection.execute(statement):
            reasons[record_id].add(reason)
    settings = CONFIG.active_detection
    window = max(settings.latency_confirmation_scans, settings.latency_recovery_scans,
                 settings.unresponsive_confirmation_scans, settings.responsive_recovery_scans)
    for record_id, in connection.execute("""
        SELECT id FROM (
            SELECT id, ROW_NUMBER() OVER (PARTITION BY local_ip ORDER BY id DESC) AS position
            FROM scans
        ) WHERE position <= ?
    """, (window,)):
        reasons[record_id].add("active_sequence")
    return reasons


def capture_protections(connection):
    reasons = defaultdict(set)
    for record_id, in connection.execute("SELECT capture_id FROM alerts WHERE capture_id IS NOT NULL"):
        reasons[record_id].add("alert_evidence")
    settings = CONFIG.passive_detection
    window = max(settings.confirmation_captures, settings.recovery_captures)
    captures = connection.execute("""
        SELECT c.id, c.local_ip, c.duration_seconds, a.adapter_id, a.method
        FROM traffic_captures c LEFT JOIN traffic_attribution a ON a.capture_id = c.id
        ORDER BY c.id DESC
    """)
    scopes = defaultdict(list)
    for record_id, ip, duration, adapter, method in captures:
        scopes[("raw", ip)].append((record_id, duration))
        if method is not None:
            scopes[("adjusted", ip, adapter, method)].append((record_id, duration))

    for (basis, *_), rows in scopes.items():
        for position, (record_id, duration) in enumerate(rows[:window]):
            reasons[record_id].add(f"{basis}_sequence")
            lower = duration * settings.min_duration_ratio
            upper = duration * settings.max_duration_ratio
            count = 0
            for index in range(position + 1, len(rows)):
                previous_id, previous_duration = rows[index]
                if lower <= previous_duration <= upper:
                    reasons[previous_id].add(f"{basis}_baseline")
                    count += 1
                    if count == settings.max_baseline_captures:
                        break
    return reasons


def classify(rows, reasons, cutoff):
    eligible = set()
    summary = Counter()
    protection = Counter()
    for record_id, value in rows:
        if cutoff is None:
            summary["unlimited"] += 1
            continue
        try:
            timestamp = datetime.fromisoformat(value)
            if timestamp.utcoffset() is None:
                raise ValueError("Naive timestamp")
        except (TypeError, ValueError):
            summary["protected"] += 1
            protection["invalid_timestamp"] += 1
            continue
        if timestamp >= cutoff:
            summary["within_window"] += 1
        elif record_id in reasons:
            summary["protected"] += 1
            protection.update(reasons[record_id])
        else:
            summary["eligible"] += 1
            eligible.add(record_id)
    return {
        "eligible": summary["eligible"],
        "protected": summary["protected"],
        "within_window": summary["within_window"],
        "unlimited": summary["unlimited"],
        "protection_reasons": dict(sorted(protection.items())),
    }, eligible


def build_preview(connection, *, scan_days=None, capture_days=None, now=None):
    if now is None:
        now = datetime.now(timezone.utc)
    result = {}
    for table, days, get_reasons, children in (
        ("scans", scan_days, scan_protections, (
            ("ping_observations", "scan_id"), ("device_observations", "scan_id"),
        )),
        ("traffic_captures", capture_days, capture_protections, (
            ("traffic_protocols", "capture_id"), ("traffic_flows", "capture_id"),
            ("traffic_attribution", "capture_id"),
        )),
    ):
        if days is not None and days < 1:
            raise ValueError("Retention days must be positive. Omit a limit for unlimited retention.")
        cutoff = None if days is None else now - timedelta(days=days)
        reasons = {} if cutoff is None else get_reasons(connection)
        rows = connection.execute(f"SELECT id, timestamp FROM {table}")
        summary, eligible = classify(rows, reasons, cutoff)
        result[table] = {
            "cutoff": cutoff.isoformat() if cutoff else None,
            **summary,
            "eligible_child_rows": {
                child: sum(count for parent, count in connection.execute(
                    f"SELECT {key}, COUNT(*) FROM {child} GROUP BY {key}"
                ) if parent in eligible)
                for child, key in children
            },
        }
    result["assets"] = {"eligible": 0, "protected": connection.execute("SELECT COUNT(*) FROM assets").fetchone()[0]}
    result["alerts"] = {"eligible": 0, "protected": connection.execute("SELECT COUNT(*) FROM alerts").fetchone()[0]}
    return result


def preview(path, *, scan_days=None, capture_days=None):
    with closing(get_connection(read_only=True, path=path)) as connection:
        connection.execute("BEGIN")
        return build_preview(connection, scan_days=scan_days, capture_days=capture_days)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True, help="Existing SQLite database")
    parser.add_argument("--scan-days", type=int)
    parser.add_argument("--capture-days", type=int)
    args = parser.parse_args()
    try:
        print(json.dumps(preview(args.database, scan_days=args.scan_days, capture_days=args.capture_days), indent=2))
    except (OSError, ValueError, OverflowError, sqlite3.Error) as error:
        parser.exit(1, f"Retention preview failed: {error}\n")


if __name__ == "__main__":
    main()
