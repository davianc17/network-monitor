---
name: architecture-review
description: >-
  Conducts architecture, boundary, coupling, and maintainability reviews for
  Network Monitor. Use when auditing modules under src/ or frontend/src/,
  evaluating proposed refactors, or checking backward compatibility.
---

# Architecture and Maintainability Review

## Scope

Review the live repository without changing API contracts, database schemas,
or detection semantics unless explicitly approved.

## Workflow

1. Check module boundaries:
   - Collection (`network_config.py`, `network.py`, `scanner.py`, `discovery.py`, `enrichment.py`, `capture.py`, `windows_probe.py`)
   - Attribution (`probe_attribution.py`)
   - Persistence (`database.py`, `traffic_database.py`, `assets.py`, `alerts.py`, `repository.py`, `retention.py`)
   - Detection (`detection.py`, `traffic_detection.py`)
   - Orchestration and interfaces (`monitor.py`, `service.py`, `main.py`, `api.py`, `readiness.py`, `config.py`, `run.py`)
   - UI (`frontend/src/pages/*`, `components/*`, `lib/*`)
2. Flag concrete defects with severity, file/line evidence, and minimal fix:
   - Separate correctness/security bugs from maintainability issues and style preferences.
   - Check for duplicated logic, implicit global state (e.g., `CONFIG`, `DB_PATH`), and missing error propagation.
   - Check for oversized files or mixed responsibilities (e.g., `src/main.py`, `frontend/src/pages/Topology.tsx`).
3. Verify no accidental artifacts or stray tracked files (`git ls-files`).
4. Present a prioritized plan before editing production source code.

## Verification

- Confirm findings against the actual file lines before reporting.
- Keep `AGENTS.md` canonical; do not duplicate its full policy text in reports.
