# Autonomous Engineering Progress Tracker

**Branch:** `refactor/engineering-quality` (base: `101136f1aa87a030e60f9db6db299f88ab1034ec`)
**Mode:** Autonomous milestone execution (all changes local & uncommitted)

## Completed Milestones

- **Review & Audit:** Created [docs/architecture-audit.md](architecture-audit.md), [docs/learning-guide.md](learning-guide.md), and 11 project-local skills under `.agents/skills/` (runtime-verified in Antigravity).
- **Phase 1 (Security, Hygiene, Frontend Lint, Coverage):** Fixed `F-01`, `F-02`, `F-05`, `F-06`, `F-07`, `F-08`; investigated `F-09` (intentionally unchanged). Coverage: 78.1% → 87.7%. `oxlint`: 6 warnings → 0.

## Active Backlog

- [x] **Milestone A (`F-03`, `F-04`):** SQLite connection reuse in `alerts.py`, `detection.py`, `traffic_detection.py`; atomic `detect_device_changes()` transaction; read-only `BEGIN` snapshot in `compare_traffic_attribution()`.
- [x] **Milestone B (Benchmarks):** Repeatable before-and-after query timings via `benchmarks/detection_queries.py`, recorded in `docs/benchmarks.md`.
- [x] **Milestone C (`F-10`):** Extracted `frontend/src/components/topology/deviceClassification.ts` and `TopologyNodes.tsx`, shrinking `Topology.tsx` by ~255 lines.
- [x] **Milestone D (Tests & Release Readiness):** Added `tests/test_transactions.py` (atomic rollback + `readiness.py` edge cases); verified 96/97 backend tests (87.9% coverage), Ruff (`F401`), `pip check`, `oxlint` (0/0), Vite build (650 ms), `offline_smoke.py`, and `restore_rehearsal.py`.

## Remaining (Outside Autonomous Boundaries)

- Optional `F-03` follow-up: single-connection reuse inside FastAPI route handlers (`scan_devices`, `traffic_protocols`, `traffic_flows`, `acknowledge`) — deferred because those routes already run in sub-millisecond local reads and `api.py` has 100% test coverage.
- Hosted Windows CI run on the release candidate (requires approved push).
- Authorized live Windows/Npcap smoke test per `docs/release-readiness.md`.
- `pip_audit` and `npm audit` against live advisory databases (blocked by offline sandbox).

## Decisions & Blockers

- **Sandbox limits:** `IcmpCreateFile` (`test_native_handle_can_be_opened_without_sending`) returns `WinError 5` inside the restricted Windows sandbox; test intentionally preserved. Outbound `pip_audit`/`npm audit` require network access.
- **Deferred (requires live infra/approval):** Hosted Windows CI on candidate commit; authorized live Npcap smoke run.
