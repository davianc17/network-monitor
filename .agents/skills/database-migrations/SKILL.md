---
name: database-migrations
description: >-
  Guides SQLite schema design, WAL configuration, foreign keys, transactions,
  additive migrations, idempotent alert writes, and backup/restore checks.
  Use when changing database.py, traffic_database.py, assets.py, alerts.py,
  repository.py, readiness.py, or retention.py.
---

# Database Integrity and Migrations

## Rules

- Never delete, reset, or test against the live database under `data/`. Always
  use disposable temporary databases (`tests/db_support.py`).
- Every connection uses `PRAGMA foreign_keys = ON` and a configured busy timeout.
  Readiness probes use `read_only=True` URI connections with a 1-second timeout.
- Keep migrations additive and atomic (`BEGIN IMMEDIATE` inside a transaction)
  so concurrent API and collector startup cannot race.
- Preserve existing historical rows, asset `custom_label`, alert IDs,
  `acknowledged_at`, and `resolved_at`.
- Keep `NEW_DEVICE` and `MAC_CHANGED` writes idempotent via
  `record_resolved_scan_event()`, and keep open alerts unique on
  `(source, rule, subject)` via `idx_open_alert`.
- Keep `retention.py` strictly read-only until a backup/restore-verified
  deletion policy is explicitly approved.

## Verification

```powershell
$env:PYTHONPATH = "src"
.venv\ci-backend\Scripts\python.exe -B -m unittest tests.test_persistence tests.test_retention tests.test_restore_rehearsal -v
```

Check `PRAGMA integrity_check` and `PRAGMA foreign_key_check` on any generated
test database.
