import sqlite3

from datetime import datetime, timezone
from config import CONFIG
from database import add_cadence_column, get_connection


ATTRIBUTION_METHOD = "windows-icmp-echo-v1"


def initialize_traffic_database():
    connection = get_connection()

    try:
        with connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS traffic_captures (
                    id INTEGER PRIMARY KEY,
                    timestamp TEXT NOT NULL,
                    local_ip TEXT NOT NULL,
                    duration_seconds REAL NOT NULL,
                    packets INTEGER NOT NULL,
                    total_bytes INTEGER NOT NULL,
                    inbound_bytes INTEGER NOT NULL,
                    outbound_bytes INTEGER NOT NULL,
                    other_bytes INTEGER NOT NULL
                );

                CREATE TABLE IF NOT EXISTS traffic_protocols (
                    capture_id INTEGER NOT NULL,
                    protocol TEXT NOT NULL,
                    packets INTEGER NOT NULL,

                    PRIMARY KEY (capture_id, protocol),

                    FOREIGN KEY (capture_id)
                    REFERENCES traffic_captures(id)
                    ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS traffic_flows (
                    id INTEGER PRIMARY KEY,
                    capture_id INTEGER NOT NULL,
                    source_ip TEXT NOT NULL,
                    destination_ip TEXT NOT NULL,
                    source_port INTEGER NOT NULL,
                    destination_port INTEGER NOT NULL,
                    protocol TEXT NOT NULL,
                    total_bytes INTEGER NOT NULL,

                    FOREIGN KEY (capture_id)
                    REFERENCES traffic_captures(id)
                    ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_traffic_timestamp
                ON traffic_captures(timestamp);

                CREATE INDEX IF NOT EXISTS idx_flow_capture
                ON traffic_flows(capture_id);

                CREATE INDEX IF NOT EXISTS idx_flow_source
                ON traffic_flows(source_ip);

                CREATE INDEX IF NOT EXISTS idx_flow_destination
                ON traffic_flows(destination_ip);

                CREATE TABLE IF NOT EXISTS traffic_attribution (
                    capture_id INTEGER PRIMARY KEY,
                    adapter_id TEXT NOT NULL,
                    method TEXT NOT NULL,
                    matched_packets INTEGER NOT NULL CHECK (matched_packets >= 0),
                    matched_bytes INTEGER NOT NULL CHECK (matched_bytes >= 0),
                    matched_outbound_bytes INTEGER NOT NULL CHECK (
                        matched_outbound_bytes BETWEEN 0 AND matched_bytes
                    ),
                    matched_only_flows INTEGER NOT NULL CHECK (matched_only_flows >= 0),
                    FOREIGN KEY (capture_id)
                    REFERENCES traffic_captures(id)
                    ON DELETE CASCADE
                );
            """)
            add_cadence_column(connection, "traffic_captures", "scheduled_duration_seconds")

    finally:
        connection.close()


def save_traffic_capture(local_ip, stats, *, scheduled_duration_seconds=None):
    connection = get_connection()

    try:
        with connection:
            cursor = connection.execute("""
                INSERT INTO traffic_captures (
                    timestamp,
                    local_ip,
                    duration_seconds,
                    packets,
                    total_bytes,
                    inbound_bytes,
                    outbound_bytes,
                    other_bytes,
                    scheduled_duration_seconds
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                datetime.now(timezone.utc).isoformat(),
                local_ip,
                stats.duration,
                stats.packets,
                stats.total_bytes,
                stats.inbound_bytes,
                stats.outbound_bytes,
                stats.other_bytes,
                scheduled_duration_seconds
            ))

            capture_id = cursor.lastrowid

            connection.executemany("""
                INSERT INTO traffic_protocols (
                    capture_id,
                    protocol,
                    packets
                )
                VALUES (?, ?, ?)
            """, [
                (capture_id, protocol, count)
                for protocol, count
                in stats.protocols.items()
            ])

            connection.executemany("""
                INSERT INTO traffic_flows (
                    capture_id,
                    source_ip,
                    destination_ip,
                    source_port,
                    destination_port,
                    protocol,
                    total_bytes
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, [
                (capture_id, *flow, size)
                for flow, size in stats.flows.items()
            ])

            attribution = stats.attribution
            if attribution is not None:
                matched_only_flows = sum(
                    size == stats.flows[flow]
                    for flow, size in attribution.flows.items()
                )
                connection.execute("""
                    INSERT INTO traffic_attribution (
                        capture_id, adapter_id, method, matched_packets,
                        matched_bytes, matched_outbound_bytes, matched_only_flows
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    capture_id, attribution.adapter_id, ATTRIBUTION_METHOD,
                    attribution.packets, attribution.total_bytes,
                    attribution.outbound_bytes, matched_only_flows
                ))

        return capture_id

    finally:
        connection.close()


def get_traffic_history(limit=CONFIG.capture.history_limit):
    connection = get_connection()
    connection.row_factory = sqlite3.Row

    try:
        return [
            dict(row)
            for row in connection.execute("""
                SELECT *
                FROM traffic_captures
                ORDER BY id DESC
                LIMIT ?
            """, (limit,))
        ]

    finally:
        connection.close()


def get_capture_flows(capture_id, limit=CONFIG.capture.flow_display_limit):
    connection = get_connection()
    connection.row_factory = sqlite3.Row

    try:
        return [
            dict(row)
            for row in connection.execute("""
                SELECT *
                FROM traffic_flows
                WHERE capture_id = ?
                ORDER BY total_bytes DESC
                LIMIT ?
            """, (capture_id, limit))
        ]

    finally:
        connection.close()
