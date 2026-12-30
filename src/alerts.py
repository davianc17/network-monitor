import logging
import sqlite3

from datetime import datetime, timezone
from database import get_connection

logger = logging.getLogger(__name__)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def create_alert_table(connection):
    connection.execute("""
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY,
            rule TEXT NOT NULL,
            severity TEXT NOT NULL,
            subject TEXT NOT NULL,
            message TEXT NOT NULL,
            source TEXT NOT NULL DEFAULT 'active',
            status TEXT NOT NULL DEFAULT 'open',
            first_seen TEXT NOT NULL,
            last_seen TEXT NOT NULL,
            resolved_at TEXT,
            acknowledged_at TEXT,
            occurrences INTEGER NOT NULL DEFAULT 1,
            scan_id INTEGER,
            capture_id INTEGER,
            current_value REAL,
            baseline_value REAL,
            threshold REAL,
            unit TEXT,
            baseline_samples INTEGER,

            FOREIGN KEY (scan_id)
                REFERENCES scans(id),

            FOREIGN KEY (capture_id)
                REFERENCES traffic_captures(id),

            CHECK (
                (source = 'active'
                    AND scan_id IS NOT NULL
                    AND capture_id IS NULL)
                OR
                (source = 'passive'
                    AND capture_id IS NOT NULL
                    AND scan_id IS NULL)
            )
        )
    """)


def initialize_alerts():
    connection = get_connection()

    try:
        with connection:
            connection.execute("BEGIN IMMEDIATE")

            columns = {
                row[1]
                for row in connection.execute(
                    "PRAGMA table_info(alerts)"
                )
            }

            if columns and "source" not in columns:
                connection.execute("""
                    ALTER TABLE alerts
                    RENAME TO alerts_legacy
                """)

                create_alert_table(connection)

                connection.execute("""
                    INSERT INTO alerts (
                        id,
                        rule,
                        severity,
                        subject,
                        message,
                        source,
                        status,
                        first_seen,
                        last_seen,
                        resolved_at,
                        occurrences,
                        scan_id
                    )
                    SELECT
                        id,
                        rule,
                        severity,
                        subject,
                        message,
                        'active',
                        status,
                        first_seen,
                        last_seen,
                        resolved_at,
                        occurrences,
                        scan_id
                    FROM alerts_legacy
                """)

                connection.execute(
                    "DROP TABLE alerts_legacy"
                )

                logger.info(
                    "Alert database migrated successfully."
                )

            else:
                create_alert_table(connection)

            connection.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS
                    idx_open_alert
                ON alerts(source, rule, subject)
                WHERE status = 'open'
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                    idx_alert_status
                ON alerts(status)
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                    idx_alert_capture
                ON alerts(capture_id)
            """)

    finally:
        connection.close()


def create_alert(
    rule,
    severity,
    subject,
    message,
    scan_id=None,
    *,
    capture_id=None,
    current_value=None,
    baseline_value=None,
    threshold=None,
    unit=None,
    baseline_samples=None,
    connection=None
):
    if (scan_id is None) == (capture_id is None):
        raise ValueError(
            "Provide exactly one scan ID or capture ID."
        )

    source = (
        "passive"
        if capture_id is not None
        else "active"
    )

    owns_connection = connection is None
    if owns_connection:
        connection = get_connection()
    now = utc_now()

    def execute_upsert():
        cursor = connection.execute("""
            INSERT INTO alerts (
                rule,
                severity,
                subject,
                message,
                source,
                first_seen,
                last_seen,
                scan_id,
                capture_id,
                current_value,
                baseline_value,
                threshold,
                unit,
                baseline_samples
            )
            VALUES (
                ?, ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?, ?, ?
            )

            ON CONFLICT(source, rule, subject)
            WHERE status = 'open'

            DO UPDATE SET
                severity = excluded.severity,
                message = excluded.message,
                last_seen = excluded.last_seen,
                occurrences = alerts.occurrences + 1,
                scan_id = excluded.scan_id,
                capture_id = excluded.capture_id,
                current_value = excluded.current_value,
                baseline_value = excluded.baseline_value,
                threshold = excluded.threshold,
                unit = excluded.unit,
                baseline_samples = excluded.baseline_samples

            WHERE
                (
                    excluded.source = 'active'
                    AND excluded.scan_id > alerts.scan_id
                )
                OR
                (
                    excluded.source = 'passive'
                    AND excluded.capture_id > alerts.capture_id
                )
        """, (
            rule,
            severity,
            subject,
            message,
            source,
            now,
            now,
            scan_id,
            capture_id,
            current_value,
            baseline_value,
            threshold,
            unit,
            baseline_samples
        ))

        changed = cursor.rowcount

        alert = connection.execute("""
            SELECT id, occurrences
            FROM alerts
            WHERE source = ?
              AND rule = ?
              AND subject = ?
              AND status = 'open'
        """, (
            source,
            rule,
            subject
        )).fetchone()
        return changed, alert

    try:
        if owns_connection:
            with connection:
                changed, alert = execute_upsert()
        else:
            changed, alert = execute_upsert()

        if changed and alert and alert[1] == 1:
            logger.warning(
                "[%s] %s | %s",
                severity.upper(),
                rule,
                message
            )

        return alert[0] if alert else None

    finally:
        if owns_connection:
            connection.close()


def record_resolved_scan_event(rule, severity, subject, message, scan_id, *, connection=None):
    """Record a one-time scan event in a single SQLite write."""
    now = utc_now()
    owns_connection = connection is None
    if owns_connection:
        connection = get_connection()
    try:
        params = (rule, severity, subject, message, now, now, now, scan_id,
                  rule, subject, scan_id)
        sql = """
            INSERT INTO alerts (
                rule, severity, subject, message, source, status,
                first_seen, last_seen, resolved_at, scan_id
            )
            SELECT ?, ?, ?, ?, 'active', 'resolved', ?, ?, ?, ?
            WHERE NOT EXISTS (
                SELECT 1 FROM alerts
                WHERE source = 'active' AND rule = ? AND subject = ?
                  AND scan_id = ?
            )
        """
        if owns_connection:
            with connection:
                cursor = connection.execute(sql, params)
        else:
            cursor = connection.execute(sql, params)
        if cursor.rowcount:
            logger.warning("[%s] %s | %s", severity.upper(), rule, message)
    finally:
        if owns_connection:
            connection.close()


def resolve_alert(rule, subject, source="active", *, connection=None):
    owns_connection = connection is None
    if owns_connection:
        connection = get_connection()

    try:
        sql = """
            UPDATE alerts
            SET
                status = 'resolved',
                resolved_at = ?
            WHERE rule = ?
              AND subject = ?
              AND source = ?
              AND status = 'open'
        """
        params = (utc_now(), rule, subject, source)
        if owns_connection:
            with connection:
                cursor = connection.execute(sql, params)
        else:
            cursor = connection.execute(sql, params)

        if cursor.rowcount:
            logger.info(
                "Alert resolved: %s | %s",
                rule,
                subject
            )

        return cursor.rowcount > 0

    finally:
        if owns_connection:
            connection.close()


def acknowledge_alert(alert_id):
    connection = get_connection()

    try:
        with connection:
            cursor = connection.execute("""
                UPDATE alerts
                SET acknowledged_at = ?
                WHERE id = ?
                  AND acknowledged_at IS NULL
            """, (
                utc_now(),
                alert_id
            ))

        return cursor.rowcount > 0

    finally:
        connection.close()


def get_alerts(open_only=False, source=None):
    connection = get_connection()
    connection.row_factory = sqlite3.Row

    try:
        query = "SELECT * FROM alerts"
        conditions = []
        parameters = []

        if open_only:
            conditions.append("status = 'open'")

        if source is not None:
            conditions.append("source = ?")
            parameters.append(source)

        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        query += " ORDER BY id DESC"

        return [
            dict(row)
            for row in connection.execute(
                query,
                parameters
            )
        ]

    finally:
        connection.close()
