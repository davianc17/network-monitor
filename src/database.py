import sqlite3
from pathlib import Path
from datetime import datetime, timezone
from config import CONFIG


DB_PATH = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "network_monitor.db"
)


def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(
        DB_PATH,
        timeout=CONFIG.service.database_timeout_seconds
    )

    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA synchronous = NORMAL")

    return connection


def initialize_database():
    connection = get_connection()

    try:
        with connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS scans (
                    id INTEGER PRIMARY KEY,
                    timestamp TEXT NOT NULL,
                    duration_seconds REAL NOT NULL,
                    local_ip TEXT NOT NULL,
                    total_hosts INTEGER NOT NULL,
                    responsive_hosts INTEGER NOT NULL
                );

                CREATE TABLE IF NOT EXISTS ping_observations (
                    id INTEGER PRIMARY KEY,
                    scan_id INTEGER NOT NULL,
                    ip_address TEXT NOT NULL,
                    responsive INTEGER NOT NULL,
                    latency_ms REAL,
                    FOREIGN KEY (scan_id) REFERENCES scans(id)
                );

                CREATE TABLE IF NOT EXISTS device_observations (
                    id INTEGER PRIMARY KEY,
                    scan_id INTEGER NOT NULL,
                    ip_address TEXT NOT NULL,
                    mac_address TEXT,
                    hostname TEXT,
                    arp_observed INTEGER NOT NULL,
                    FOREIGN KEY (scan_id) REFERENCES scans(id)
                );

                CREATE INDEX IF NOT EXISTS idx_ping_ip
                ON ping_observations(ip_address);

                CREATE INDEX IF NOT EXISTS idx_device_mac
                ON device_observations(mac_address);

                CREATE INDEX IF NOT EXISTS idx_ping_scan
                ON ping_observations(scan_id);

                CREATE INDEX IF NOT EXISTS idx_device_scan
                ON device_observations(scan_id);
            """)
    finally:
        connection.close()


def save_scan(local_ip, duration, results, devices):
    connection = get_connection()

    try:
        with connection:
            cursor = connection.execute("""
                INSERT INTO scans (
                    timestamp,
                    duration_seconds,
                    local_ip,
                    total_hosts,
                    responsive_hosts
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                datetime.now(timezone.utc).isoformat(),
                duration,
                local_ip,
                len(results),
                sum(result.responsive for result in results)
            ))

            scan_id = cursor.lastrowid

            connection.executemany("""
                INSERT INTO ping_observations (
                    scan_id,
                    ip_address,
                    responsive,
                    latency_ms
                )
                VALUES (?, ?, ?, ?)
            """, [
                (
                    scan_id,
                    result.ip,
                    int(result.responsive),
                    result.latency_ms
                )
                for result in results
            ])

            connection.executemany("""
                INSERT INTO device_observations (
                    scan_id,
                    ip_address,
                    mac_address,
                    hostname,
                    arp_observed
                )
                VALUES (?, ?, ?, ?, ?)
            """, [
                (
                    scan_id,
                    device.ip,
                    device.mac,
                    device.hostname,
                    int(device.arp_observed)
                )
                for device in devices
            ])

        return scan_id

    finally:
        connection.close()

def configure_database():
    connection = get_connection()

    try:
        mode = connection.execute(
            "PRAGMA journal_mode = WAL"
        ).fetchone()[0]

        if mode.lower() != "wal":
            raise RuntimeError(
                "Unable to enable SQLite WAL mode."
            )

    finally:
        connection.close()
