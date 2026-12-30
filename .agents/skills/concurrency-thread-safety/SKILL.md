---
name: concurrency-thread-safety
description: >-
  Reviews and guides thread safety, shared state, worker lifecycle, stop
  signaling, bounded shutdown, and SQLite contention across service.py,
  probe_attribution.py, scanner.py, and run.py. Use when changing threading,
  signals, or background worker logic.
---

# Concurrency and Thread Safety

## Shared Resources to Audit

- `ProbeRegistry._probes`: Guarded by `self._lock`; every read, expiry sweep,
  insert, and match must stay under the lock.
- `MonitoringService.stop_event`: Checked before submitting/running probes, in
  Scapy `stop_filter`, and in `stop_event.wait(...)` loops.
- `MonitoringService.attribution_failed`: Guarded by `attribution_lock` so
  fallback transitions and logging occur once.
- SQLite writes: Multiple threads and the API process can touch the same WAL
  database. Expect transient `SQLITE_BUSY`/`SQLITE_LOCKED` errors and keep
  migrations inside `BEGIN IMMEDIATE`.
- Process signals: Windows `run.py` spawns children with
  `CREATE_NEW_PROCESS_GROUP` and sends `CTRL_BREAK_EVENT`; `run_service()`
  registers `SIGBREAK` only on the main thread.

## Rules

- Always join workers against a single shared monotonic deadline.
- Discard partial captures when `stop_event` is set so incomplete windows never
  enter the statistical baseline.
- Never silently swallow fatal worker exits; propagate via `ServiceFailure`.
- Do not claim blocked native calls (`IcmpSendEcho2Ex`, Npcap, `gethostbyaddr`)
  can be interrupted safely from Python.

## Verification

```powershell
$env:PYTHONPATH = "src"
.venv\ci-backend\Scripts\python.exe -B -m unittest tests.test_service tests.test_launcher -v
```
