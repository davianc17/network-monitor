import sqlite3

from database import get_connection, is_sqlite_row_id


SCAN_FIELDS = "id, timestamp, duration_seconds, local_ip, total_hosts, responsive_hosts"
CAPTURE_FIELDS = """id, timestamp, local_ip, duration_seconds, packets, total_bytes,
                    inbound_bytes, outbound_bytes, other_bytes"""


def fetch_all(query, parameters=()):
    connection = get_connection()
    connection.row_factory = sqlite3.Row

    try:
        return [
            dict(row)
            for row in connection.execute(
                query, parameters
            )
        ]
    finally:
        connection.close()


def fetch_one(query, parameters=()):
    connection = get_connection()
    connection.row_factory = sqlite3.Row

    try:
        row = connection.execute(
            query, parameters
        ).fetchone()

        return dict(row) if row else None

    finally:
        connection.close()


def get_overview():
    connection = get_connection()
    connection.row_factory = sqlite3.Row

    try:
        connection.execute("BEGIN")

        totals = dict(connection.execute("""
            SELECT
                (SELECT COUNT(*) FROM assets)
                    AS registered_assets,

                (SELECT COUNT(*) FROM scans)
                    AS total_scans,

                (SELECT COUNT(*) FROM traffic_captures)
                    AS total_captures,

                (SELECT COUNT(*) FROM alerts)
                    AS total_alerts,

                (SELECT COUNT(*) FROM alerts
                    WHERE status = 'open')
                    AS open_alerts,

                (SELECT COUNT(*) FROM alerts
                    WHERE status = 'open'
                    AND acknowledged_at IS NULL)
                    AS unacknowledged_alerts
        """).fetchone())

        latest_scan = connection.execute(f"""
            SELECT {SCAN_FIELDS}
            FROM scans
            ORDER BY id DESC
            LIMIT 1
        """).fetchone()

        latest_capture = connection.execute(f"""
            SELECT {CAPTURE_FIELDS},
                total_bytes * 8.0 /
                    NULLIF(duration_seconds, 0) /
                    1000000 AS mbps,

                packets * 1.0 /
                    NULLIF(duration_seconds, 0)
                    AS packets_per_second

            FROM traffic_captures
            ORDER BY id DESC
            LIMIT 1
        """).fetchone()

        totals["latest_scan"] = (
            dict(latest_scan)
            if latest_scan else None
        )

        totals["latest_capture"] = (
            dict(latest_capture)
            if latest_capture else None
        )

        return totals

    finally:
        connection.close()


def get_scans(limit=50):
    return fetch_all(f"""
        SELECT {SCAN_FIELDS}
        FROM scans
        ORDER BY id DESC
        LIMIT ?
    """, (limit,))


def get_scan(scan_id):
    if not is_sqlite_row_id(scan_id):
        return None
    return fetch_one(f"""
        SELECT {SCAN_FIELDS}
        FROM scans
        WHERE id = ?
    """, (scan_id,))


def get_scan_devices(scan_id):
    return fetch_all("""
        SELECT
            d.ip_address,
            d.mac_address,
            d.hostname,
            d.arp_observed,
            p.responsive AS icmp_responsive,
            p.latency_ms

        FROM device_observations d

        LEFT JOIN ping_observations p
            ON d.scan_id = p.scan_id
            AND d.ip_address = p.ip_address

        WHERE d.scan_id = ?
        ORDER BY d.ip_address
    """, (scan_id,))


def get_traffic(limit=50):
    return fetch_all(f"""
        SELECT {CAPTURE_FIELDS},
            total_bytes * 8.0 /
                NULLIF(duration_seconds, 0) /
                1000000 AS mbps,

            packets * 1.0 /
                NULLIF(duration_seconds, 0)
                AS packets_per_second

        FROM traffic_captures
        ORDER BY id DESC
        LIMIT ?
    """, (limit,))


def get_capture(capture_id):
    if not is_sqlite_row_id(capture_id):
        return None
    return fetch_one(f"""
        SELECT {CAPTURE_FIELDS},
            total_bytes * 8.0 /
                NULLIF(duration_seconds, 0) /
                1000000 AS mbps,

            packets * 1.0 /
                NULLIF(duration_seconds, 0)
                AS packets_per_second

        FROM traffic_captures
        WHERE id = ?
    """, (capture_id,))


def get_protocols(capture_id):
    return fetch_all("""
        SELECT
            protocol,
            packets
        FROM traffic_protocols
        WHERE capture_id = ?
        ORDER BY packets DESC
    """, (capture_id,))


def get_asset(asset_id):
    if not is_sqlite_row_id(asset_id):
        return None
    return fetch_one("""
        SELECT *
        FROM assets
        WHERE id = ?
    """, (asset_id,))


def get_alert(alert_id):
    if not is_sqlite_row_id(alert_id):
        return None
    return fetch_one("""
        SELECT *
        FROM alerts
        WHERE id = ?
    """, (alert_id,))


def get_alert_history(
    limit=100,
    status=None,
    source=None,
    severity=None
):
    query = "SELECT * FROM alerts"

    conditions = []
    parameters = []

    if status is not None:
        conditions.append("status = ?")
        parameters.append(status)

    if source is not None:
        conditions.append("source = ?")
        parameters.append(source)

    if severity is not None:
        conditions.append("severity = ?")
        parameters.append(severity)

    if conditions:
        query += " WHERE " + " AND ".join(
            conditions
        )

    query += " ORDER BY id DESC LIMIT ?"
    parameters.append(limit)

    return fetch_all(query, parameters)
