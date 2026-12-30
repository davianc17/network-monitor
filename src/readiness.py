import sqlite3
from contextlib import closing
from datetime import datetime, timezone

from config import CONFIG
from database import get_connection


SCHEMA_PROBES = (
    "SELECT id, timestamp, local_ip, duration_seconds, total_hosts, responsive_hosts FROM scans LIMIT 0",
    "SELECT scan_id, ip_address, responsive, latency_ms FROM ping_observations LIMIT 0",
    "SELECT scan_id, ip_address, mac_address, hostname, arp_observed FROM device_observations LIMIT 0",
    "SELECT id, network_scope, current_ip, mac_address, last_scan_id, custom_label FROM assets LIMIT 0",
    """SELECT id, timestamp, local_ip, duration_seconds, packets, total_bytes,
              inbound_bytes, outbound_bytes, other_bytes FROM traffic_captures LIMIT 0""",
    "SELECT capture_id, protocol, packets FROM traffic_protocols LIMIT 0",
    """SELECT capture_id, source_ip, destination_ip, source_port, destination_port, protocol,
              total_bytes FROM traffic_flows LIMIT 0""",
    """SELECT capture_id, adapter_id, method, matched_packets, matched_bytes,
              matched_outbound_bytes, matched_only_flows FROM traffic_attribution LIMIT 0""",
    """SELECT id, source, status, rule, severity, subject, message, first_seen, last_seen,
              resolved_at, acknowledged_at, occurrences, scan_id, capture_id FROM alerts LIMIT 0""",
)


def telemetry_status(*, uptime, now=None):
    """Report storage readiness and independent collection freshness."""
    if now is None:
        now = datetime.now(timezone.utc)
    try:
        # A readiness probe should neither create a database nor wait as long as a writer.
        with closing(get_connection(read_only=True, timeout=1)) as connection:
            connection.execute("BEGIN")
            for statement in SCHEMA_PROBES:
                connection.execute(statement)
            scan = connection.execute(
                "SELECT timestamp, scheduled_interval_seconds FROM scans ORDER BY id DESC LIMIT 1"
            ).fetchone()
            capture = connection.execute(
                """SELECT timestamp, scheduled_duration_seconds
                   FROM traffic_captures ORDER BY id DESC LIMIT 1"""
            ).fetchone()
    except (sqlite3.Error, OSError):
        return {
            "readiness": "unavailable",
            "active": {"state": "unavailable", "last_seen": None},
            "passive": {"state": "unavailable", "last_seen": None},
        }
    return {
        "readiness": "ready",
        "active": freshness(scan, CONFIG.discovery.scan_interval, uptime, now),
        "passive": freshness(capture, CONFIG.capture.duration_seconds, uptime, now),
    }


def freshness(row, interval, uptime, now):
    if row is not None and row[1] is not None:
        interval = row[1]
    window = interval * 2 + max(10, CONFIG.service.retry_delay_seconds)
    if row is None:
        return {"state": "starting" if uptime < window else "unavailable", "last_seen": None}
    try:
        timestamp = datetime.fromisoformat(row[0])
        if timestamp.utcoffset() is None:
            raise ValueError("Naive timestamp")
        age = (now - timestamp).total_seconds()
    except (TypeError, ValueError):
        return {"state": "unavailable", "last_seen": None}
    if age < -10:
        return {"state": "unavailable", "last_seen": None}
    return {"state": "fresh" if age <= window else "stale", "last_seen": row[0]}
