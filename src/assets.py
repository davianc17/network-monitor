import sqlite3

from database import get_connection, is_sqlite_row_id


def initialize_assets():
    connection = get_connection()

    try:
        with connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS assets (
                    id INTEGER PRIMARY KEY,
                    network_scope TEXT NOT NULL,
                    mac_address TEXT NOT NULL,
                    current_ip TEXT NOT NULL,
                    hostname TEXT,
                    manufacturer TEXT,
                    custom_label TEXT,
                    locally_administered INTEGER NOT NULL,
                    is_local INTEGER NOT NULL,
                    first_seen TEXT NOT NULL,
                    last_seen TEXT NOT NULL,
                    observations INTEGER NOT NULL DEFAULT 1,
                    last_scan_id INTEGER NOT NULL,

                    UNIQUE(network_scope, mac_address),

                    FOREIGN KEY (last_scan_id)
                    REFERENCES scans(id)
                );

                CREATE INDEX IF NOT EXISTS idx_asset_ip
                ON assets(current_ip);

                CREATE INDEX IF NOT EXISTS idx_asset_last_seen
                ON assets(last_seen);
            """)
    finally:
        connection.close()


def update_assets(devices, local_ip, scan_id):
    connection = get_connection()

    try:
        with connection:
            timestamp = connection.execute("""
                SELECT timestamp
                FROM scans
                WHERE id = ?
            """, (scan_id,)).fetchone()[0]

            connection.executemany("""
                INSERT INTO assets (
                    network_scope,
                    mac_address,
                    current_ip,
                    hostname,
                    manufacturer,
                    locally_administered,
                    is_local,
                    first_seen,
                    last_seen,
                    last_scan_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

                ON CONFLICT(network_scope, mac_address)
                DO UPDATE SET
                    current_ip = excluded.current_ip,

                    hostname = COALESCE(
                        excluded.hostname,
                        assets.hostname
                    ),

                    manufacturer = COALESCE(
                        excluded.manufacturer,
                        assets.manufacturer
                    ),

                    locally_administered =
                        excluded.locally_administered,

                    is_local = excluded.is_local,

                    last_seen = excluded.last_seen,

                    observations = assets.observations + 1,

                    last_scan_id = excluded.last_scan_id

                WHERE excluded.last_scan_id >
                      assets.last_scan_id
            """, [
                (
                    local_ip,
                    device.mac,
                    device.ip,
                    device.hostname,
                    device.manufacturer,
                    int(device.locally_administered),
                    int(device.is_local),
                    timestamp,
                    timestamp,
                    scan_id
                )
                for device in devices
                if device.mac
            ])

    finally:
        connection.close()


def get_assets():
    connection = get_connection()
    connection.row_factory = sqlite3.Row

    try:
        return [
            dict(row)
            for row in connection.execute("""
                SELECT *
                FROM assets
                ORDER BY id
            """)
        ]
    finally:
        connection.close()


def label_asset(asset_id, label):
    return label_asset_and_get(asset_id, label) is not None


def label_asset_and_get(asset_id, label):
    if not is_sqlite_row_id(asset_id):
        return None
    connection = get_connection()
    connection.row_factory = sqlite3.Row

    try:
        with connection:
            row = connection.execute("""
                UPDATE assets
                SET custom_label = ?
                WHERE id = ?
                RETURNING *
            """, (label, asset_id)).fetchone()
            return dict(row) if row is not None else None

    finally:
        connection.close()
