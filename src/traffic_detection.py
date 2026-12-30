import logging
import sqlite3

from statistics import median

from config import CONFIG
from database import get_connection
from alerts import create_alert, resolve_alert


logger = logging.getLogger(__name__)


CAPTURE_METRICS_SQL = """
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
"""

ADJUSTED_METRICS_SQL = """
    SELECT
        c.id, c.local_ip, c.duration_seconds, a.adapter_id, a.method,
        c.total_bytes - a.matched_bytes AS total_bytes,
        c.outbound_bytes - a.matched_outbound_bytes AS outbound_bytes,
        c.packets - a.matched_packets AS packets,
        c.flow_count - a.matched_only_flows AS flow_count
    FROM (""" + CAPTURE_METRICS_SQL + """) c
    JOIN traffic_attribution a ON a.capture_id = c.id
"""


def get_capture_metrics(connection, capture_id):
    return connection.execute(
        CAPTURE_METRICS_SQL + """
            WHERE c.id = ?
        """,
        (capture_id,)
    ).fetchone()


def get_baseline(connection, capture, *, adjusted=False):
    settings = CONFIG.passive_detection
    query = ADJUSTED_METRICS_SQL if adjusted else CAPTURE_METRICS_SQL
    scope = "AND a.adapter_id = ? AND a.method = ?" if adjusted else ""
    scope_params = (capture["adapter_id"], capture["method"]) if adjusted else ()

    return connection.execute(
        query + """
            WHERE c.id < ?
              AND c.local_ip = ?
              AND c.duration_seconds BETWEEN ? AND ?
        """ + scope + """
            ORDER BY c.id DESC
            LIMIT ?
        """,
        (
            capture["id"],
            capture["local_ip"],
            capture["duration_seconds"]
            * settings.min_duration_ratio,
            capture["duration_seconds"]
            * settings.max_duration_ratio,
            *scope_params,
            settings.max_baseline_captures
        )
    ).fetchall()


def get_recent_captures(connection, capture, limit):
    return connection.execute(
        CAPTURE_METRICS_SQL + """
            WHERE c.id <= ?
              AND c.local_ip = ?
            ORDER BY c.id DESC
            LIMIT ?
        """,
        (
            capture["id"],
            capture["local_ip"],
            limit
        )
    ).fetchall()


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


def calculate_threshold(values, minimum):
    settings = CONFIG.passive_detection

    baseline = median(values)

    mad = median(
        abs(value - baseline)
        for value in values
    )

    robust_deviation = 1.4826 * mad

    threshold = max(
        minimum,
        baseline * settings.spike_multiplier,
        baseline
        + settings.mad_multiplier * robust_deviation
    )

    return baseline, mad, threshold


def get_rules():
    settings = CONFIG.passive_detection

    return [
        (
            "BANDWIDTH_SPIKE",
            "bandwidth",
            settings.min_bandwidth_mbps,
            "Mbps",
            settings.detect_bandwidth_spikes
        ),
        (
            "PACKET_RATE_SPIKE",
            "packet_rate",
            settings.min_packet_rate,
            "packets/sec",
            settings.detect_packet_rate_spikes
        ),
        (
            "OUTBOUND_VOLUME_SPIKE",
            "outbound",
            settings.min_outbound_mbps,
            "Mbps",
            settings.detect_outbound_spikes
        ),
        (
            "FLOW_COUNT_SPIKE",
            "flow_rate",
            settings.min_flow_rate,
            "flows/sec",
            settings.detect_flow_count_spikes
        )
    ]


def evaluate_capture_metrics(
    connection,
    capture,
    rules,
    *,
    adjusted=False
):
    settings = CONFIG.passive_detection

    if capture["duration_seconds"] <= 0:
        return None

    baseline = get_baseline(
        connection,
        capture,
        adjusted=adjusted
    )

    if len(baseline) < settings.min_baseline_captures:
        return None

    current = calculate_metrics(capture)

    historical = [
        calculate_metrics(row)
        for row in baseline
    ]

    evaluations = {}

    for rule, metric, minimum, unit, enabled in rules:
        if not enabled:
            continue

        values = [
            row[metric]
            for row in historical
        ]

        baseline_value, mad, threshold = (
            calculate_threshold(values, minimum)
        )

        current_value = current[metric]

        evaluations[rule] = {
            "rule": rule,
            "severity": "low",
            "capture_id": capture["id"],
            "local_ip": capture["local_ip"],
            "current_value": current_value,
            "baseline_value": baseline_value,
            "threshold": threshold,
            "mad": mad,
            "unit": unit,
            "baseline_samples": len(baseline),
            "anomalous": current_value > threshold
        }

    return evaluations


def compare_traffic_attribution(capture_id):
    """Compare raw and adjusted measurements without changing alert state."""
    connection = get_connection(read_only=True)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("BEGIN")
        adjusted = connection.execute(
            ADJUSTED_METRICS_SQL + " WHERE c.id = ?", (capture_id,)
        ).fetchone()
        if adjusted is None:
            return None

        raw = get_capture_metrics(connection, capture_id)
        rules = get_rules()
        comparison = {
            "raw_metrics": calculate_metrics(raw),
            "adjusted_metrics": calculate_metrics(adjusted),
            "raw_evaluations": evaluate_capture_metrics(connection, raw, rules),
            "adjusted_evaluations": evaluate_capture_metrics(
                connection, adjusted, rules, adjusted=True
            ),
        }
        adjusted_evaluations = comparison["adjusted_evaluations"]
        adjusted_exceedances = None
        if adjusted_evaluations is not None:
            adjusted_exceedances = [
                rule for rule, result in adjusted_evaluations.items()
                if result["anomalous"]
            ]
        logger.info(
            "Capture %d attribution comparison | raw rates %s | adjusted rates %s | "
            "adjusted threshold exceedances %s",
            capture_id,
            comparison["raw_metrics"],
            comparison["adjusted_metrics"],
            "baseline warming up" if adjusted_exceedances is None else adjusted_exceedances,
        )
        return comparison
    finally:
        connection.close()


def has_consecutive_results(
    evaluations,
    rule,
    count,
    anomalous
):
    if count < 1:
        raise ValueError(
            "Confirmation and recovery counts "
            "must be positive."
        )

    if len(evaluations) < count:
        return False

    for evaluation in evaluations[:count]:
        if evaluation is None:
            return False

        result = evaluation.get(rule)

        if result is None:
            return False

        if result["anomalous"] != anomalous:
            return False

    return True


def get_open_rules(connection, subject):
    rows = connection.execute("""
        SELECT rule
        FROM alerts
        WHERE source = 'passive'
          AND subject = ?
          AND status = 'open'
    """, (subject,)).fetchall()

    return {row["rule"] for row in rows}


def evaluate_traffic(capture_id):
    settings = CONFIG.passive_detection
    rules = get_rules()

    history_limit = max(
        settings.confirmation_captures,
        settings.recovery_captures
    )

    connection = get_connection()
    connection.row_factory = sqlite3.Row

    try:
        capture = get_capture_metrics(
            connection,
            capture_id
        )

        if capture is None:
            raise ValueError("Capture not found.")

        subject = capture["local_ip"]

        latest_id = connection.execute("""
            SELECT MAX(id)
            FROM traffic_captures
            WHERE local_ip = ?
        """, (subject,)).fetchone()[0]

        if capture_id != latest_id:
            raise ValueError(
                "Only the latest capture for this "
                "interface can update live alerts."
            )

        recent = get_recent_captures(
            connection,
            capture,
            history_limit
        )

        evaluations = []

        for recent_capture in recent:
            comparable = (
                capture["duration_seconds"]
                * settings.min_duration_ratio
                <= recent_capture["duration_seconds"]
                <= capture["duration_seconds"]
                * settings.max_duration_ratio
            )

            if not comparable:
                evaluations.append(None)
                continue

            evaluations.append(
                evaluate_capture_metrics(
                    connection,
                    recent_capture,
                    rules
                )
            )

        open_rules = get_open_rules(
            connection,
            subject
        )

    finally:
        connection.close()

    if not evaluations or evaluations[0] is None:
        logger.info(
            "Traffic baseline warming up or "
            "capture metrics unavailable."
        )

        return []

    current = evaluations[0]
    detections = []

    connection = get_connection()
    try:
        with connection:
            for rule, result in current.items():

                confirmed = has_consecutive_results(
                    evaluations,
                    rule,
                    settings.confirmation_captures,
                    anomalous=True
                )

                recovered = has_consecutive_results(
                    evaluations,
                    rule,
                    settings.recovery_captures,
                    anomalous=False
                )

                if recovered:
                    resolve_alert(
                        rule,
                        subject,
                        source="passive",
                        connection=connection
                    )

                    continue

                if not result["anomalous"]:
                    continue

                if not confirmed and rule not in open_rules:
                    logger.info(
                        "%s exceeded threshold; "
                        "awaiting confirmation.",
                        rule
                    )

                    continue

                unit = result["unit"]

                message = (
                    f"{rule}: observed "
                    f"{result['current_value']:.2f} {unit}, "
                    f"historical median "
                    f"{result['baseline_value']:.2f} {unit}, "
                    f"threshold "
                    f"{result['threshold']:.2f} {unit}, "
                    f"MAD {result['mad']:.2f} {unit}. "
                    f"Statistical traffic anomaly; "
                    f"not evidence of malicious activity."
                )

                alert_id = create_alert(
                    rule=rule,
                    severity=result["severity"],
                    subject=subject,
                    message=message,
                    capture_id=capture_id,
                    current_value=result["current_value"],
                    baseline_value=result["baseline_value"],
                    threshold=result["threshold"],
                    unit=unit,
                    baseline_samples=result["baseline_samples"],
                    connection=connection
                )

                detections.append({
                    **result,
                    "alert_id": alert_id
                })
    finally:
        connection.close()

    return detections
