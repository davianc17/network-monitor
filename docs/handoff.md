# Engineering handoff

Use [AGENTS.md](../AGENTS.md) for canonical project instructions,
[benchmarks.md](benchmarks.md) for prior measurements, and
[release-readiness.md](release-readiness.md) for the v1.0 checklist.

## Candidate status

Integrated v1.0.0 release candidate on `refactor/engineering-quality`,
combining `audit/backend` (`f99c7d0`, merge `bee6f59`) and
`release/frontend` (`de0a4b3`, merge `c9af1e8`) over `17351f3`.
No v1.0.0 tag, release, merge to `main`, or push has occurred.
Use `git rev-parse HEAD` and `git status --short --branch` to identify the
exact candidate revision. The earlier hosted workflow
[52625092559](https://github.com/davianc17/network-monitor/actions/runs/52625092559)
passed for `e1e1d4d` and predates this candidate.

The candidate includes:
- Backend audit fixes: single-transaction latest-observation guards for
  active and passive alerts, validated Windows adapter/IPv4 gateway
  selection with malformed ARP skipping, outer-header flow accounting,
  64-bit SQLite row ID bounds checks, and atomic `UPDATE ... RETURNING *`
  asset label updates.
- Frontend reliability and accessibility fixes: route-level
  `ErrorBoundary`, numeric/date formatter guards, FastAPI error detail
  extraction, stale version clearing on error, retained `(0)` protocol
  filter option, cancel/Escape error resets, and ARIA landmarks/labels.
- Automated frontend regression tests (`npm.cmd test`, Vitest + React
  Testing Library, 6 files / 14 tests) wired into `.github/workflows/ci.yml`.
- Native Windows deployment guide in [deployment.md](deployment.md).
- Raw metrics still drive passive alerts. Adjusted detection remains
  comparison-only. API and SQLite schema contracts are preserved.

## Verified before integration

- Backend audit (`f99c7d0`): 103/103 tests passed (89.82% statements,
  82.31% branches, 88.032% combined), Ruff, `compileall`, `pip check`,
  `pip_audit`, offline smoke, retention preview, and restore rehearsal.
- Frontend track (`de0a4b3`): 6 test files / 14 tests passed, `oxlint src`
  (0 warnings, 0 errors), `tsc -b && vite build`, `npm audit
  --audit-level=high` (0 vulnerabilities).
- Integrated offline acceptance, browser acceptance across all 6 routes,
  version reconciliation to `1.0.0` (`aa122db`), and controlled live
  Windows/Npcap acceptance (7 scans, 12 captures, 2 adjusted comparison
  evaluations, 0.77 s graceful shutdown, exit 0, WAL integrity `ok`,
  dashboard reporting `API v1.0.0`) are recorded in
  [benchmarks.md](benchmarks.md) and
  `C:\Users\dcabr\network-monitor-coordination\INTEGRATION.md`.

## Remaining release gates

1. Final targeted audit by Codex on the integrated `refactor/engineering-quality`
   candidate.
2. Push (when approved) and verify both hosted Windows CI jobs on the
   integrated candidate commit.
3. Confirm loopback-only release scope, unlimited retention note, and
   known limitations (large-subnet allocation, localized Windows command
   output, telemetry-before-post-processing interruptions, adapter-visible
   traffic) before merging to `main` or tagging `v1.0.0`.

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
