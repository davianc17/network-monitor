import logging
from datetime import datetime, timezone

from database import get_connection


logger = logging.getLogger(__name__)


def initialize_alerts():
    connection = get_connection()

    try:
        with connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS alerts (
                    id INTEGER PRIMARY KEY,
                    rule TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    message TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'open',
                    first_seen TEXT NOT NULL,
                    last_seen TEXT NOT NULL,
                    resolved_at TEXT,
                    occurrences INTEGER NOT NULL DEFAULT 1,
                    scan_id INTEGER NOT NULL,
                    FOREIGN KEY (scan_id) REFERENCES scans(id)
                );

                CREATE UNIQUE INDEX IF NOT EXISTS
                idx_open_alert
                ON alerts(rule, subject)
                WHERE status = 'open';

                CREATE INDEX IF NOT EXISTS idx_alert_status
                ON alerts(status);
            """)
    finally:
        connection.close()


def create_alert(rule, severity, subject, message, scan_id):
    connection = get_connection()
    now = datetime.now(timezone.utc).isoformat()

    try:
        with connection:
            cursor = connection.execute("""
                INSERT INTO alerts (
                    rule, severity, subject, message,
                    first_seen, last_seen, scan_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)

                ON CONFLICT(rule, subject)
                WHERE status = 'open'

                DO UPDATE SET
                    last_seen = excluded.last_seen,
                    message = excluded.message,
                    occurrences = alerts.occurrences + 1,
                    scan_id = excluded.scan_id
            """, (
                rule, severity, subject, message,
                now, now, scan_id
            ))

            alert = connection.execute("""
                SELECT occurrences
                FROM alerts
                WHERE rule = ?
                AND subject = ?
                AND status = 'open'
            """, (rule, subject)).fetchone()

        if alert and alert[0] == 1:
            logger.warning(
                "[%s] %s | %s",
                severity.upper(),
                rule,
                message
            )

    finally:
        connection.close()


def resolve_alert(rule, subject):
    connection = get_connection()
    now = datetime.now(timezone.utc).isoformat()

    try:
        with connection:
            cursor = connection.execute("""
                UPDATE alerts
                SET status = 'resolved',
                    resolved_at = ?
                WHERE rule = ?
                AND subject = ?
                AND status = 'open'
            """, (now, rule, subject))

        if cursor.rowcount:
            logger.info(
                "Alert resolved: %s | %s",
                rule,
                subject
            )

    finally:
        connection.close()


def get_alerts(open_only=False):
    connection = get_connection()
    connection.row_factory = __import__("sqlite3").Row

    try:
        query = "SELECT * FROM alerts"

        if open_only:
            query += " WHERE status = 'open'"

        query += " ORDER BY id DESC"

        return [
            dict(row)
            for row in connection.execute(query)
        ]

    finally:
        connection.close()