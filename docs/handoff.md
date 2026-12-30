# Engineering handoff

Use [AGENTS.md](../AGENTS.md) for canonical project instructions,
[benchmarks.md](benchmarks.md) for prior measurements, and
[release-readiness.md](release-readiness.md) for the v1.0 checklist.

## Candidate status

This is the source-publication handoff, without a v1.0 tag or release.
Use `git rev-parse HEAD` and `git status --short --branch` to identify the
published revision and worktree state. The earlier hosted workflow
[52625092559](https://github.com/davianc17/network-monitor/actions/runs/52625092559)
passed for `e1e1d4d`. It predates the current candidate.

The candidate includes idempotent device-change events, bounded service
shutdown and fatal exit handling, independent API readiness and telemetry
freshness, an offline smoke runner, a synthetic SQLite backup and restore
rehearsal, and a read-only retention preview. New observations record the
effective cadence, including CLI overrides. Older rows use API configuration.
Windows Ctrl+Break now invokes launcher child cleanup. Raw metrics still
drive alerts. Adjusted detection remains comparison-only.

## Verified before publication

- All 73 backend tests passed with 78.0% combined coverage. Ruff, dependency
  checks, offline smoke, frontend lint, TypeScript, and production build
  passed. Existing frontend and Starlette warnings remain.
- The SQLite rehearsal verified 55 synthetic rows across nine tables, alert
  acknowledgment, an asset label committed in WAL, attribution, integrity,
  and foreign keys.
- An offline Windows Ctrl+Break test verified cleanup with a synthetic child.
  It did not exercise live Npcap shutdown. Historical benchmarks are preserved.

## Remaining release gates

1. Check both hosted Windows CI jobs for the published candidate and record
   their run URL and conclusions. Local verification is complete.
2. Obtain separate confirmation of the adapter and authorized subnet before
   live traffic. Use the [isolated live procedure](release-readiness.md#live-network-smoke-procedure)
   with shared TOML and a disposable database. Verify Npcap access, discovery,
   capture and attribution, dashboard status, shutdown, and SQLite integrity.
3. Confirm the loopback-only release scope and finalize packaging and notes
   before considering a v1.0 tag or release. Retention remains read-only.

## Engineering review branch (`refactor/engineering-quality`)

Branched locally from published `main` (`101136f1aa87a030e60f9db6db299f88ab1034ec`).
All changes are local and uncommitted. No API contracts, database schemas, or
detection rules were changed.

### Completed Phase 1 (2026-12-30)

- **Skills runtime verified in Antigravity:** All 11 project-local skills under
  `.agents/skills/` were dynamically discovered and loaded in Antigravity.
  Gemini CLI and Codex compatibility is verified against open directory-format
  documentation (not runtime-executed in this session).
- **Security & correctness:** Fixed `F-01` (validated IPv4 input before
  PowerShell invocation in `src/enrichment.py`), `F-02` (removed stray tracked
  `git show --stat` file), `F-07` (removed unused imports, delegated
  `lookup_hostname` to `resolve_hostname`, enabled Ruff `F401` in CI), and
  `F-08` (strict IPv4 octet & integer range validation in `src/network.py`).
  Investigated `F-09` (`passive_worker` `return`) and kept it unchanged as
  intentional stop-path control flow.
- **Frontend quality:** Fixed all 6 React Compiler `oxlint` warnings in
  `Traffic.tsx` and `Topology.tsx` (`F-06`).
- **Automated testing:** Added `tests/test_discovery.py`,
  `tests/test_enrichment.py`, `tests/test_capture.py`, and
  `tests/test_monitor.py`; expanded `tests/test_network.py` and
  `tests/test_cli.py`. Coverage rose from **78.1%** to **87.7%** (+9.6 pp).
- **Docs updated:** [docs/architecture-audit.md](architecture-audit.md) and
  [docs/learning-guide.md](learning-guide.md).

### Verification on this branch (2026-12-30)

- Backend `compileall`, Ruff (`E9,F63,F7,F82,F401`), `pip check`: passed.
- Backend `unittest` (sandboxed): 92/93 passed, **87.7%** combined coverage.
  1 error in `test_native_handle_can_be_opened_without_sending` (`WinError 5`
  from `IcmpCreateFile` inside the restricted Windows sandbox; test left intact).
- Offline smoke (`scripts/offline_smoke.py`): passed (`raw_packets: 2`,
  `matched_packets: 1`).
- Frontend `oxlint src`: **0 warnings, 0 errors**.
- Frontend `tsc -b && vite build`: passed (677 ms; existing React Compiler
  runtime directive warning unchanged).
- `git diff --check`: clean.
### Completed Autonomous Milestones (2026-12-30)

- **`F-03` & `F-04` (transactions & snapshots):** Optional `connection=None`
  in `src/alerts.py`, atomic `detect_device_changes()` and detection write
  transactions, and read-only `BEGIN` snapshot in
  `compare_traffic_attribution()`. See
  [docs/benchmarks.md](benchmarks.md) for the reproducible before/after
  timings (`evaluate_scan()` 115.252 ms → 5.224 ms, −95.5%).
- **`F-10` (`Topology.tsx` decomposition):** Extracted
  `frontend/src/components/topology/deviceClassification.ts` and
  `TopologyNodes.tsx`.
- **Tests & coverage:** Added `tests/test_transactions.py` (atomic rollback,
  caller-owned connection, `readiness.py` edge cases). Backend suite:
  **96/97 passed** (1 sandbox `WinError 5` on `IcmpCreateFile`), **87.9%**
  combined coverage (`readiness.py`, `discovery.py`, `enrichment.py`,
  `network.py`, `api.py`, `assets.py`, `repository.py`, `traffic_database.py`
  all at 100%).
- **Verification:** `compileall`, Ruff (`E9,F63,F7,F82,F401`), `pip check`,
  `offline_smoke.py`, `restore_rehearsal.py` (9 tables, 55 rows, integrity ok),
  frontend `oxlint src` (0 warnings, 0 errors), and `tsc -b && vite build`
  (650 ms) all passed.
- **Progress record:** [docs/engineering-progress.md](engineering-progress.md).

### Remaining gates (outside autonomous boundaries)

- Optional `F-03` minor remainder in `src/api.py` route existence checks.
- Live `pip_audit` / `npm audit` (requires network access).
- Hosted Windows CI run on candidate commit (requires approved push).
- Authorized live Windows/Npcap smoke test per `docs/release-readiness.md`.
- Do not claim v1.0 release readiness.
