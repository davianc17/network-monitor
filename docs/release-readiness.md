# Release readiness

## Reliability and health

The workers retry temporary collection errors after a stop-aware delay.
SQLite busy and locked errors are retryable at the next cycle. Schema errors,
constraint failures, and unexpected programming errors are fatal. The service
signals its sibling, joins workers against a shared deadline, and reports a
failure to the CLI. The launcher requests shutdown for its remaining children
and returns a failure if a child exited unexpectedly or required a forced stop.
Recovery starts a new cycle. It does not repeat a partially completed cycle or
roll back a previously committed scan or capture. For example, a scan can be
stored even if a later asset or alert write fails.

The default service shutdown wait is 35 seconds, configurable as
`service.shutdown_timeout_seconds` (1–300 seconds). The launcher (`run.py`)
adds a 5-second allowance (`shutdown_timeout_seconds + 5`, 40 seconds default
total) before requesting forced termination. Ordinary network
subprocesses have explicit timeouts. Queued probes skip work after stop.
Scapy's packet callback can notice cancellation when a packet arrives, but an
idle capture can wait for its configured timeout. A canceled partial capture
is discarded so it does not enter the detector's baseline. There is no safe
way to interrupt a blocked native driver or system DNS call in a Python
thread. A timed-out worker is reported, and the launcher can request process
tree termination after its deadline. Force termination is a last resort.
Controlled live Windows/Npcap shutdown completed on the development host at
`aa122db`; independent clean-machine and broader hardware validation remain
untested.

| Endpoint | Meaning |
| --- | --- |
| `GET /api/health` | Legacy connection response, preserved for existing clients |
| `GET /api/live` | API process is responding |
| `GET /api/ready` | Required transport and schema are available, or HTTP 503 |
| `GET /api/status` | API liveness, schema readiness, and independent active and passive freshness |

Freshness uses the age of the newest persisted observation. Each allowed age
is twice the interval or duration recorded by the collector, plus the
greater of 10 seconds and the configured retry delay. Historical rows and
one-off scans without recorded cadence use the API schedule. Elapsed capture
time is stored separately. A ready but empty
database reports `starting` during this API startup window, then
`unavailable`. Older telemetry is `stale`. These are observation states;
a fresh row does not prove the collector is still running. Share the same
TOML between the service and API for startup thresholds and other settings.
New observations reflect collector CLI overrides. If startup initialization fails, the
API still serves liveness. Fix storage access and restart the API or allow the
collector to initialize the shared database. Readiness probes use a read-only
connection and do not create a missing database.

The cadence migration adds nullable columns under a SQLite write lock and
does not backfill existing observations. It preserves evidence references
and acknowledgments. Existing API scan, traffic, and overview payloads retain
their original fields. The launcher handles Windows Ctrl+Break through its
normal child cleanup path.

## Offline release smoke test

Run from the repository root using the Windows lock in a fresh environment.
Use the built-in detection settings for the smoke sequence. The runner
requires a new path outside the default data directory. It rejects existing
files and the configured database, and leaves the synthetic database for
inspection. It uses in-process FastAPI and mocked network operations.

```powershell
$env:PYTHONPATH = "src"
$smokeDb = Join-Path ([IO.Path]::GetTempPath()) ("network-monitor-offline-{0}.db" -f [guid]::NewGuid())
& .venv/release-local/Scripts/python.exe -B scripts/offline_smoke.py --database $smokeDb
& .venv/release-local/Scripts/python.exe -B -m retention --database $smokeDb --scan-days 30 --capture-days 30
```

Expect active latency confirmation and recovery, passive packet-rate
confirmation and recovery, stable acknowledgment and replay, successful
API reads, two raw synthetic echo packets and one attributed packet,
unchanged adjusted mixed-flow count, clean worker shutdown, and passing
SQLite integrity and foreign-key checks.

## Live-network smoke procedure

Perform this separately after explicit approval for the selected adapter,
subnet, and control target. Use non-elevated operation where the installed
Npcap policy permits it. Abort if the adapter or database path is unexpected.

Before approval, record the expected adapter name, local IPv4 address and
mask, exact authorized CIDR, and on-link control peer if any. Confirm Windows,
the locked Python environment, Npcap adapter access, a free loopback API port,
and that no other monitor is scanning that subnet. The scanner selects the
first eligible adapter and scans its entire computed usable host range.
If the selected range exceeds the authorized scope or a VPN or adapter
change makes the selection uncertain, stop before starting the service.

1. Create an empty disposable directory. Choose a new file there and set
   `NETWORK_MONITOR_DB` to its absolute path in both fresh PowerShell
   terminals. Confirm the path is outside repository `data/` and is not
   the operational database. Select the same TOML in both terminals, or use
   built-in cadence. Check adapter selection with
   `python -c "from network_config import get_active_adapter; print(get_active_adapter())"`
   with `PYTHONPATH=src`. Keep address output local.
   Derive the exact CIDR from the selected IPv4 address and mask using
   `ipaddress.IPv4Network((ip, mask), strict=False)` and verify it matches
   the approved range. Recheck the adapter before starting both terminals.
2. Start the API with
   `python -m uvicorn api:app --app-dir src --host 127.0.0.1 --port 8000`.
   Check `/api/live`, `/api/ready`, and `/api/status`. Expect readiness
   with startup collection states on the fresh database. Start
   `python src/main.py --service` in the other terminal.
3. Check `/api/scans`, `/api/assets`, `/api/traffic`, capture protocol
   and flow routes, and `/api/alerts`. Expect independent fresh timestamps
   and increasing scan and capture IDs. Check that raw evaluation logs
   precede comparison logs. For comparison thresholds, collect 12 compatible
   captures with the default 10-sample minimum. An actual anomaly is not a
   pass criterion, since the offline sequence validates its lifecycle.
   Default expected traffic is one IPv4 ICMP echo per usable address per
   60-second scan, with possible neighbor-resolution ARP. Allow roughly
   six minutes for 12 captures and leave optional hostname resolution off.
4. If explicitly approved, send one ordinary Windows echo to the chosen
   peer during capture. The ordinary echo should remain raw while a matching
   service probe is attributed. Use an authorized, short in-memory inspection
   if packet-level confirmation is needed. Keep packet data out of reports.
5. Stop the monitor and API normally with Ctrl+C. Record exit status,
   shutdown duration, and whether a partial capture was discarded. Reopen
   only the disposable database with `database.get_connection(read_only=True)`
   after confirming the environment path. Check `PRAGMA journal_mode`,
   `PRAGMA integrity_check`, and `PRAGMA foreign_key_check`. Confirm no
   process owned by the smoke run remains. Keep only sanitized results.
   Record the monitor and API PIDs at startup. Measure from Ctrl+C to each
   process exit, note any nonzero exit or forced stop, and verify that the
   original database is outside both processes' configured path.

## Retention preview and archive policy

Use `python -m retention --database <existing-file>` with `PYTHONPATH=src`.
The default is unlimited. Optional `--scan-days` and `--capture-days`
calculate independent UTC cutoffs. The command opens one read-only snapshot.
It reports age-eligible parent and child counts, older protected counts, and
protection reasons. Reasons can overlap. Rows inside the age window are
reported separately. The preview does not remove, anonymize, compact, or
archive rows and is not a disk-space estimate.

All assets and alerts remain protected. Scans or captures referenced by
alerts and asset last-scan references remain intact, including alert
acknowledgments and evidence. Active detection also keeps recent sequences
per network, first-seen MAC and first responsive observations, and recent
MAC evidence per host. Passive detection protects recent sequences and
compatible preceding baselines for raw scopes and adjusted adapter/method
scopes. A synthetic test builds a projected database using inserts only and
compares detector results with the full fixture.

These rules target current detection at the existing settings and recent
capture durations. They do not promise equivalent replay for every archived
capture, configuration change, or novel capture duration. Run large previews
on a consistent backup when practical. Snapshot readers can delay WAL
checkpoints. A future cleanup policy needs explicit approval, a consistent
SQLite backup that includes committed WAL state, a manifest with schema
version and policy, retention of original IDs and relationships, and a restore
drill into a separate database. Verify row totals, asset labels, alert
acknowledgments and evidence, integrity and foreign keys, and sample detector
results after restore before authorizing deletion. Measure disk use separately
from row counts.

### Isolated backup and restore rehearsal

The rehearsal creates its own synthetic source, backup, and restored files in
one new directory. It accepts no source database path. With the locked
environment and `PYTHONPATH=src`, run:

```powershell
$rehearsal = Join-Path ([IO.Path]::GetTempPath()) ("network-monitor-restore-{0}" -f [guid]::NewGuid())
& .venv/release-local/Scripts/python.exe -B -m scripts.restore_rehearsal --directory $rehearsal
```

It uses SQLite's online backup API while the synthetic source has a committed
asset label in WAL. It restores the backup into a different file, then
compares complete rows and schema across both copies with the source.
It checks alert acknowledgment and resolution, the asset label, matched
attribution, SQLite integrity, and foreign keys. Existing rehearsal directories
are rejected and the generated files remain available for inspection. This
validates a synthetic round trip, not a production backup, cross-version
restore, or retention execution.

## v1.0 checklist

- [x] Final independent Codex audit of `8d984b3` completed with no
  release-blocking findings: 103 backend tests passed (89.83% statements,
  82.31% branches, 88.04% combined), 14 frontend tests passed, zero known
  dependency advisories at audit time, and independently verified live
  database counts and accounting invariants.
- [x] Existing hosted CI succeeded for the committed baseline (`e1e1d4d`).
- [x] Integrated candidate dependency install, backend audit suite (103 tests),
  offline smoke, restore rehearsal, frontend lint, Vitest regression suite
  (14 tests), TypeScript, and production build verified locally.
- [x] Native Windows deployment guide added in [deployment.md](deployment.md).
- [x] Read-only retention preview and archive/restore requirements documented.
- [ ] Verify hosted CI for the intended `v1.0.0` candidate after approved publication.
- [x] Execute the authorized live acceptance on the development host (`aa122db`)
  with Npcap: 7 scans, 12 compatible captures, 10 warming-up comparison
  entries + 10 separate baseline messages, 2 full adjusted comparison
  evaluations, WAL integrity `ok`, and 0 FK/accounting violations (independently
  verified). Reported run observations: 370.84 s elapsed, 0.77 s graceful
  shutdown (exit 0), 0 orphan collector processes, and live dashboard showing
  `API v1.0.0`.
- [ ] Validate independent clean-machine installation and broader hardware
  compatibility (not yet validated).
- [ ] Confirm loopback-only release scope and document unbounded storage if
  no cleanup policy is approved.
- [x] Rehearse synthetic backup and restore, including committed WAL data,
  alert acknowledgment, asset metadata, and attribution.
- [x] Verify effective cadence overrides, historical fallback, and the
  launcher Ctrl+Break path with synthetic and offline checks.
- [x] Complete interactive browser acceptance across all six routes
  (including confirmed `.field` CSS padding fix).
- [ ] Finalize release packaging and notes before tagging/publishing `v1.0.0`.
  Rehearse on an approved representative backup before enabling any future
  retention cleanup.

## Known operational limitations

- Large subnets eagerly allocate host lists and futures during scanning.
- Windows adapter parsing relies on English-language `ipconfig` output.
- Scans and captures persist before downstream asset/alert post-processing;
  a later failure or interruption can leave telemetry without derived state.
- Switched Ethernet capture is adapter-visible only, not network-wide.
- Local API is loopback-only and unauthenticated; retention is unlimited.
- Transient lazy-route render failures can recover using **Try again**, but
  rejected lazy imports may require **Reload page**.
- Fresh dependency installation and live acceptance completed on the
  development host only; independent clean-machine installation and broader
  hardware compatibility have not been validated.
