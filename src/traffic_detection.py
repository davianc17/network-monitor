import logging
import sqlite3

from statistics import median
from database import get_connection
from alerts import create_alert, resolve_alert

logger = logging.getLogger(__name__)

MIN_BASELINE_CAPTURES = 10
MAX_BASELINE_CAPTURES = 30

SPIKE_MULTIPLIER = 3.0

MIN_BANDWIDTH_MBPS = 1.0
MIN_PACKET_RATE = 100
MIN_OUTBOUND_MBPS = 0.5
MIN_FLOW_RATE = 2.0


def get_capture_metrics(connection, capture_id):
    return connection.execute("""
        SELECT
            c.id,
            c.local_ip,
            c.duration_seconds,
            c.total_bytes,
            c.outbound_bytes,
            c.packets,
            (
                SELECT COUNT(*)
                FROM traffic_flows f
                WHERE f.capture_id = c.id
            ) AS flow_count
        FROM traffic_captures c
        WHERE c.id = ?
    """, (capture_id,)).fetchone()


def get_baseline(connection, capture):
    return connection.execute("""
        SELECT
            c.duration_seconds,
            c.total_bytes,
            c.outbound_bytes,
            c.packets,
            (
                SELECT COUNT(*)
                FROM traffic_flows f
                WHERE f.capture_id = c.id
            ) AS flow_count
        FROM traffic_captures c
        WHERE c.id < ?
          AND c.local_ip = ?
          AND c.duration_seconds BETWEEN ? AND ?
        ORDER BY c.id DESC
        LIMIT ?
    """, (
        capture["id"],
        capture["local_ip"],
        capture["duration_seconds"] * 0.8,
        capture["duration_seconds"] * 1.2,
        MAX_BASELINE_CAPTURES
    )).fetchall()


def calculate_metrics(capture):
    duration = max(
        capture["duration_seconds"],
        0.001
    )

    return {
        "bandwidth": (
            capture["total_bytes"] * 8
            / duration / 1_000_000
        ),

        "outbound": (
            capture["outbound_bytes"] * 8
            / duration / 1_000_000
        ),

        "packet_rate": (
            capture["packets"] / duration
        ),

        "flow_rate": (
            capture["flow_count"] / duration
        )
    }


def evaluate_traffic(capture_id):
    connection = get_connection()
    connection.row_factory = sqlite3.Row

    try:
        capture = get_capture_metrics(
            connection,
            capture_id
        )

        if capture is None:
            raise ValueError("Capture not found.")

        latest_id = connection.execute("""
            SELECT MAX(id)
            FROM traffic_captures
            WHERE local_ip = ?
        """, (capture["local_ip"],)).fetchone()[0]

        if capture_id != latest_id:
            raise ValueError(
                "Only the latest capture for this "
                "interface can update live alerts."
            )

        baseline = get_baseline(
            connection,
            capture
        )

    finally:
        connection.close()

    if len(baseline) < MIN_BASELINE_CAPTURES:
        logger.info(
            "Traffic baseline warming up: %d/%d captures",
            len(baseline),
            MIN_BASELINE_CAPTURES
        )

        return []

    current = calculate_metrics(capture)

    historical = [
        calculate_metrics(row)
        for row in baseline
    ]

    rules = [
        (
            "BANDWIDTH_SPIKE",
            "bandwidth",
            MIN_BANDWIDTH_MBPS,
            "Mbps"
        ),
        (
            "PACKET_RATE_SPIKE",
            "packet_rate",
            MIN_PACKET_RATE,
            "packets/sec"
        ),
        (
            "OUTBOUND_VOLUME_SPIKE",
            "outbound",
            MIN_OUTBOUND_MBPS,
            "Mbps"
        ),
        (
            "FLOW_COUNT_SPIKE",
            "flow_rate",
            MIN_FLOW_RATE,
            "flows/sec"
        )
    ]

    detections = []
    subject = capture["local_ip"]

    for rule, metric, minimum, unit in rules:
        baseline_value = median(
            row[metric]
            for row in historical
        )

        threshold = max(
            baseline_value * SPIKE_MULTIPLIER,
            minimum
        )

        current_value = current[metric]

        if current_value <= threshold:
            resolve_alert(
                rule,
                subject,
                source="passive"
            )

            continue

        message = (
            f"{rule}: observed "
            f"{current_value:.2f} {unit}, "
            f"historical median "
            f"{baseline_value:.2f} {unit}, "
            f"threshold {threshold:.2f} {unit}"
        )

        alert_id = create_alert(
            rule=rule,
            severity="low",
            subject=subject,
            message=message,
            capture_id=capture_id,
            current_value=current_value,
            baseline_value=baseline_value,
            threshold=threshold,
            unit=unit,
            baseline_samples=len(baseline)
        )

        detections.append({
            "alert_id": alert_id,
            "rule": rule,
            "severity": "low",
            "capture_id": capture_id,
            "local_ip": subject,
            "current_value": current_value,
            "baseline_value": baseline_value,
            "threshold": threshold,
            "unit": unit,
            "baseline_samples": len(baseline)
        })

    return detections