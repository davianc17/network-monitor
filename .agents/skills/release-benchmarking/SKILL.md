---
name: release-benchmarking
description: >-
  Executes and records Network Monitor's offline release smoke checks,
  synthetic SQLite backup/restore rehearsals, read-only retention previews,
  and repeatable packet-accounting benchmarks. Use when evaluating release
  readiness or measuring performance changes.
---

# Release Readiness and Benchmarking

## Offline Verification Procedures

Use disposable paths outside `data/` for every rehearsal and smoke test.

```powershell
$env:PYTHONPATH = "src"
$smokeDb = Join-Path ([IO.Path]::GetTempPath()) ("nm-smoke-{0}.db" -f [guid]::NewGuid())
.venv\ci-backend\Scripts\python.exe -B scripts/offline_smoke.py --database $smokeDb
.venv\ci-backend\Scripts\python.exe -B -m retention --database $smokeDb --scan-days 30 --capture-days 30

$rehearsal = Join-Path ([IO.Path]::GetTempPath()) ("nm-restore-{0}" -f [guid]::NewGuid())
.venv\ci-backend\Scripts\python.exe -B -m scripts.restore_rehearsal --directory $rehearsal

.venv\ci-backend\Scripts\python.exe -B benchmarks/packet_accounting.py --rounds 30 --repeats 7
```

## Reporting Rules

- Label synthetic benchmarks, offline smoke checks, and live checks clearly.
- Record date, Git revision, environment, dataset size, command, sample count,
  spread/range, and measurement limits in `docs/benchmarks.md`.
- Do not claim v1.0 release readiness while hosted candidate CI or authorized
  live Windows/Npcap validation remain incomplete.
