"""Back up and restore only a newly generated synthetic smoke database."""

import argparse
import json
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path

import database
from scripts.offline_smoke import isolated_path, require, smoke


TABLES = (
    "scans", "ping_observations", "device_observations", "assets", "alerts",
    "traffic_captures", "traffic_protocols", "traffic_flows", "traffic_attribution",
)


def snapshot(path):
    with closing(database.get_connection(read_only=True, path=path)) as connection:
        connection.execute("BEGIN")
        require(connection.execute("PRAGMA integrity_check").fetchall() == [("ok",)],
                "SQLite integrity check failed.")
        require(not connection.execute("PRAGMA foreign_key_check").fetchall(),
                "SQLite foreign-key check failed.")
        rows = {table: Counter(connection.execute(f"SELECT * FROM {table}")) for table in TABLES}
        schema = connection.execute("""
            SELECT type, name, tbl_name, sql FROM sqlite_master ORDER BY type, name
        """).fetchall()
    return rows, schema


def copy_database(source, target):
    with (
        closing(database.get_connection(read_only=True, path=source)) as reader,
        closing(database.get_connection(path=target)) as writer,
    ):
        reader.backup(writer)


def rehearse(directory):
    directory = Path(directory).resolve()
    if directory.is_relative_to(database.DEFAULT_DB_PATH.resolve().parent):
        raise ValueError("Choose a new directory outside the production data directory.")
    directory.mkdir(exist_ok=False)
    source = directory / "synthetic.db"
    archive = isolated_path(directory / "backup.db")
    restored = isolated_path(directory / "restored.db")
    smoke(source)

    # Leave a committed change in the synthetic WAL during the backup.
    with closing(database.get_connection(path=source)) as writer:
        writer.execute("PRAGMA wal_autocheckpoint = 0")
        with writer:
            changed = writer.execute("UPDATE assets SET custom_label = ?", ("Rehearsal label",))
        require(changed.rowcount > 0, "The synthetic fixture produced no assets.")
        require(source.with_name(source.name + "-wal").stat().st_size > 32,
                "The rehearsal did not produce committed WAL frames.")
        expected = snapshot(source)
        copy_database(source, archive)

    require(snapshot(archive) == expected, "Backup differs from the synthetic source.")
    copy_database(archive, restored)
    actual, schema = snapshot(restored)
    require((actual, schema) == expected, "Restore differs from the synthetic source.")
    with closing(database.get_connection(read_only=True, path=restored)) as reader:
        acknowledged = reader.execute("""
            SELECT COUNT(*) FROM alerts WHERE acknowledged_at IS NOT NULL AND resolved_at IS NOT NULL
        """).fetchone()[0]
        require(acknowledged > 0, "No acknowledged and resolved alerts were restored.")
        require(reader.execute("SELECT COUNT(*) FROM assets WHERE custom_label = 'Rehearsal label'").fetchone()[0] > 0,
                "The committed WAL asset label was not restored.")
        require(reader.execute("SELECT SUM(matched_packets) FROM traffic_attribution").fetchone()[0] == 1,
                "Tagged attribution evidence was not restored.")
    return {
        "result": "passed",
        "tables_compared": len(actual),
        "rows": {table: sum(rows.values()) for table, rows in actual.items()},
        "acknowledged_resolved_alerts": acknowledged,
        "integrity": "ok",
        "foreign_key_violations": 0,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True, help="New directory for synthetic files")
    args = parser.parse_args()
    try:
        print(json.dumps(rehearse(args.directory)))
    except (OSError, ValueError, RuntimeError, sqlite3.Error) as error:
        parser.exit(1, f"Restore rehearsal failed: {error}\n")


if __name__ == "__main__":
    main()
