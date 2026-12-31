# Architecture, Maintainability, Security, and DX Audit

**Branch:** `refactor/engineering-quality` (branched from published `main` at `101136f1aa87a030e60f9db6db299f88ab1034ec`)
**Date:** 2026-12-30
**Scope:** Full read-only review of `src/`, `frontend/src/`, `run.py`, `scripts/`, `benchmarks/`, `tests/`, `.github/workflows/ci.yml`, and root repository hygiene. No production source code or API contracts were modified.

---

## Executive Summary

Network Monitor has strong engineering fundamentals for an independent portfolio system: strict WAL-backed SQLite persistence with foreign keys, additive atomic migrations, loopback-only API defaults, validated TOML configuration, robust median/MAD anomaly detection, SHA-pinned GitHub Actions, and solid regression coverage around detection, attribution, and persistence.

The audit identified **10 concrete engineering findings** (0 Critical, 1 High, 5 Medium, 4 Low) plus **3 subjective/style notes** separated explicitly from real defects.

---

## Prioritized Findings

### High

#### F-01: PowerShell string interpolation in `get_local_mac()`
- **Location:** [src/enrichment.py](file:///c:/Users/dcabr/network-monitor/src/enrichment.py#L41-L55)
- **Evidence:** `f"Get-NetIPAddress -IPAddress '{local_ip}' | ..."` is passed to `powershell -NoProfile -Command`.
- **Risk:** `local_ip` currently comes from `ipconfig`, but if a malformed or adversarial string ever enters that code path (e.g., localized output, refactored caller, or future API input), PowerShell command injection becomes possible.
- **Recommended fix:** Validate `local_ip` with `str(ipaddress.IPv4Address(local_ip))` immediately before building the command, or better yet, resolve the local MAC via Python/Scapy (`get_capture_interface(local_ip).mac`, which is already used in `src/capture.py`) or `iphlpapi.dll` without spawning PowerShell at all.

---

### Medium

#### F-02: Stray accidentally committed file in repository root
- **Location:** Repository root, tracked in Git as `"hboard and historical telemetry views\357\200\242"` (visible in `git ls-files` and `Get-ChildItem`).
- **Evidence:** Appears to be a truncated commit-message fragment with a private-use Unicode quote character (`U+F022`), accidentally created during a shell command.
- **Risk:** Repository hygiene defect; can confuse Windows tooling, scripts, or contributors.
- **Recommended fix:** Remove with `git rm` in an approved cleanup commit.

#### F-03: SQLite connection lifecycle and N+1 query patterns in detection & API
- **Location:**
  - [src/detection.py](file:///c:/Users/dcabr/network-monitor/src/detection.py#L31-L91) (`detect_device_changes` opens a connection, then calls `record_resolved_scan_event`, which opens a **new** write connection per device inside a loop)
  - [src/detection.py](file:///c:/Users/dcabr/network-monitor/src/detection.py#L350-L392) (`detect_network_conditions` queries `get_recent_observations` per host and calls `create_alert`/`resolve_alert`, each opening a separate connection)
  - [src/traffic_detection.py](file:///c:/Users/dcabr/network-monitor/src/traffic_detection.py#L365-L386) (loops over `recent` captures and calls `evaluate_capture_metrics` separately, re-executing baseline SQL queries each time; then opens new connections for `create_alert`/`resolve_alert`)
  - [src/api.py](file:///c:/Users/dcabr/network-monitor/src/api.py#L220-L336) (routes such as `scan_devices`, `traffic_protocols`, `traffic_flows`, and `acknowledge` open 2 separate connections: one for existence check and one for data/mutation)
- **Risk:** On larger subnets or high write contention, repeated connect/close cycles and separate read/write transactions increase `SQLITE_BUSY` risk and latency. In `detect_device_changes`, a mid-loop write failure leaves partial events recorded while the rest of the loop aborts.
- **Recommended fix:** Add optional `connection=None` parameters to helper functions so `evaluate_scan`, `evaluate_traffic`, and API routes can reuse a single connection (and single transaction where atomic writes are desired).

#### F-04: `traffic_attribution` and `compare_traffic_attribution()` lack a single read snapshot
- **Location:** [src/traffic_detection.py](file:///c:/Users/dcabr/network-monitor/src/traffic_detection.py#L232-L270)
- **Evidence:** `compare_traffic_attribution()` opens a connection without `BEGIN` (read transaction), executes 4 separate queries (`adjusted`, `raw`, raw baseline, adjusted baseline), and logs raw/adjusted comparison.
- **Risk:** Low in single-writer service mode, but a concurrent capture insert between queries can produce inconsistent baseline views if run while another collector writes.
- **Recommended fix:** Wrap read-only multi-query sequences in `with closing(get_connection(read_only=True))` and `connection.execute("BEGIN")`, matching the cleaner pattern already used in `src/readiness.py` and `src/retention.py`.

#### F-05: Under-tested core collection and CLI modules
- **Location:** Coverage report from `unittest discover -s tests` (see Section 5 below):
  - `src/discovery.py`: **12.7%** (34/41 statements missed)
  - `src/enrichment.py`: **24.6%** (38/55 statements missed)
  - `src/main.py`: **38.1%** (116/195 statements missed)
  - `src/capture.py`: **54.5%** (54/137 statements missed)
  - `src/monitor.py`: **63.1%** (19/55 statements missed)
- **Risk:** Parsing bugs in `arp -a` output, LAA MAC detection, `manuf` fallback, IPv6/DNS/ARP packet classification, or CLI flag dispatch could regress silently.
- **Recommended fix:** Add mocked unit tests for `discovery.get_arp_table()`, `discovery.discover_devices()`, `enrichment.is_locally_administered()` / `get_manufacturer()` / `enrich_devices()`, and `capture.classify_protocol()` / `process_packet()` edge cases (IPv6, DNS, non-Ethernet frames, broadcast/multicast `other_bytes`).

#### F-06: Frontend `oxlint` warnings (React Compiler compatibility)
- **Location:**
  - [frontend/src/pages/Traffic.tsx](file:///c:/Users/dcabr/network-monitor/frontend/src/pages/Traffic.tsx#L160-L166) (`SortHeader` declared inside render — 4 warnings)
  - [frontend/src/pages/Topology.tsx](file:///c:/Users/dcabr/network-monitor/frontend/src/pages/Topology.tsx#L179-L222) (`getDeviceIcon` component selected dynamically inside `DeviceNodeComponent` — 1 warning)
  - [frontend/src/pages/Topology.tsx](file:///c:/Users/dcabr/network-monitor/frontend/src/pages/Topology.tsx#L554-L565) (`setNodes` + `setLayoutVersion` called synchronously inside `useEffect` — 1 warning)
- **Risk:** No runtime breakage today, but causes React Compiler to skip optimization and creates unnecessary re-renders on `Traffic` table headers and `Topology` filter updates.
- **Recommended fix:** Move `SortHeader` to module scope (passing `sortField`, `ascending`, and `onSort` as props); render device icons via an explicit `switch` returning JSX in `DeviceNodeComponent`; reset `Topology` layout inside `handleSearchChange` / `handleFilterChange` event handlers instead of an effect.

---

### Low

#### F-07: Unused imports and minor dead code
- **Location:**
  - [src/enrichment.py](file:///c:/Users/dcabr/network-monitor/src/enrichment.py#L1-L4): `uuid` and `json` are imported but never used.
  - [src/capture.py](file:///c:/Users/dcabr/network-monitor/src/capture.py#L3): `ipaddress` is imported but never used.
  - [src/discovery.py](file:///c:/Users/dcabr/network-monitor/src/discovery.py#L51-L55): `resolve_hostname()` duplicates [src/enrichment.py](file:///c:/Users/dcabr/network-monitor/src/enrichment.py#L91-L95) `lookup_hostname()`.
- **Evidence:** Ruff is currently run with `--select E9,F63,F7,F82`, so `F401` (unused import) is not reported in CI.
- **Recommended fix:** Remove unused imports, consolidate `resolve_hostname`/`lookup_hostname`, and consider adding `F401` to Ruff checks once cleaned up.

#### F-08: `src/network.py` lacks IPv4 input validation and uses verbose manual loops
- **Location:** [src/network.py](file:///c:/Users/dcabr/network-monitor/src/network.py#L1-L54)
- **Evidence:** Functions like `ip_to_int` and `calculate_network_address` split strings on `"."` and call `int()` without validating octet count or `0..255` bounds. On a `/31` or `/32` subnet, `range(network_address + 1, broadcast_address)` cleanly returns `[]`, which `monitor.py` handles.
- **Recommended fix:** Keep the educational bitwise implementation if desired, or add a small validation helper checking 4 octets in `0..255` (and consider documenting why `ipaddress.IPv4Network` exists in the stdlib as a reference check).

#### F-09: `src/service.py` `passive_worker` uses `return` instead of `break` on stop
- **Location:** [src/service.py](file:///c:/Users/dcabr/network-monitor/src/service.py#L162-L163)
- **Evidence:** `if stats is None: return` exits through `finally`, which works properly. However, `break` is more idiomatic for loop termination and ensures any future post-loop cleanup runs.
- **Recommended fix:** Replace `return` with `break` during the next refactor of `service.py`.

#### F-10: `Topology.tsx` is a 1,071-line component
- **Location:** [frontend/src/pages/Topology.tsx](file:///c:/Users/dcabr/network-monitor/frontend/src/pages/Topology.tsx)
- **Evidence:** Combines device-type heuristics, icon mapping, two custom React Flow node components, radial graph layout math, inspector sidebar, filter toolbar, and metric cards in one file.
- **Risk:** Harder to read, test, and maintain as a student project.
- **Recommended fix:** Extract pure helpers (`topologyLayout.ts` or `deviceClassification.ts`) and custom nodes (`TopologyNodes.tsx`) into `frontend/src/components/topology/`.

---

## Subjective / Stylistic Observations (Not Defects)

These are intentionally separated from concrete defects and do **not** require action:
1. **Mixed line endings (CRLF vs LF):** Many older files use CRLF while newer files (`readiness.py`, `retention.py`, `probe_attribution.py`) use LF. Adding a `.gitattributes` file could normalize this in the future, but is cosmetic.
2. **String-based `local_ip` as `network_scope`:** Works cleanly for a single-subnet home/lab monitor, and is already documented as a known limitation in `AGENTS.md`. Changing it to CIDR would require a schema migration and careful backward compatibility.
3. **Inline formatting of `mbps` in SQL (`repository.py`) vs. Python (`traffic_detection.py`):** Slightly duplicated formulas, though each is simple and consistent.

---

## Strengths Confirmed

- **SQLite integrity & WAL discipline:** Every connection enables `PRAGMA foreign_keys = ON`; additive cadence migrations use `BEGIN IMMEDIATE`; `readiness.py` uses read-only URI connections with a 1-second timeout.
- **Attribution isolation:** `windows_probe.py` isolates `ctypes` bindings for `iphlpapi.dll`, closes handles in `finally`, and falls back cleanly to ordinary `ping` without poisoning raw metrics.
- **Robust statistics:** `traffic_detection.py` strictly excludes the current capture from its own baseline (`WHERE c.id < ?`), uses median + scaled MAD (`1.4826 * MAD`), requires comparable durations, and enforces consecutive confirmation/recovery hysteresis.
- **Reproducible CI:** `.github/workflows/ci.yml` pins GitHub Actions by commit SHA, uses `permissions: contents: read`, verifies `requirements-ci.txt` hashes, checks `pip_audit`, and runs `npm audit --audit-level=high`.
- **Safe API defaults:** FastAPI binds to loopback via `CONFIG.api.host`, restricts CORS origins to loopback, and uses Pydantic validation with bounded query limits (`max_query_limit = 500`).

---

## Implementation Phase 1 Status (2026-12-30)

Implemented locally and uncommitted on `refactor/engineering-quality`:

- **Fixed `F-01` (High):** `src/enrichment.py:get_local_mac()` now validates `local_ip` via `ipaddress.IPv4Address` before constructing the PowerShell command and passes `-AddressFamily IPv4 -IPAddress`. Malformed and malicious inputs are rejected without invoking `subprocess.run`.
- **Fixed `F-02` (Medium):** Verified the stray file `"hboard and historical telemetry views\357\200\242"` was an accidental `git show --stat` dump from commit `becd8d26` with zero code references, and removed it via `git rm`.
- **Fixed `F-05` (Medium):** Added focused offline regression suites (`tests/test_discovery.py`, `tests/test_enrichment.py`, `tests/test_capture.py`, `tests/test_monitor.py`) and expanded `tests/test_network.py` and `tests/test_cli.py`. Combined backend coverage rose from **78.1%** to **87.7%** (+9.6 percentage points; 92/93 passed, 1 sandbox-blocked native ICMP handle error).
- **Fixed `F-06` (Medium):** Moved `SortHeader` to module scope in `frontend/src/pages/Traffic.tsx`, replaced dynamic component lookup with JSX `renderDeviceIcon()` in `frontend/src/pages/Topology.tsx`, and moved layout reset into `handleSearchChange`/`handleFilterChange` handlers. `oxlint src` now reports **0 warnings and 0 errors**.
- **Fixed `F-07` (Low):** Removed unused imports (`ipaddress` in `capture.py`, `uuid`/`json` in `enrichment.py`), delegated `enrichment.lookup_hostname()` to `discovery.resolve_hostname()`, and enabled Ruff `F401` in `.github/workflows/ci.yml`.
- **Fixed `F-08` (Low):** Added strict `_parse_ipv4_octets()` and `int_to_ip()` range validation in `src/network.py` while preserving behavior for valid IPv4 networks including `/31` and `/32`.
- **Investigated `F-09` (Low — intentionally unchanged):** In `src/service.py`, `passive_worker` returns when `capture_traffic()` yields `None` (which only happens when `stop_event` is set). Both `return` and `break` run `finally` and exit cleanly, so no stylistic change was made.
- **Deferred to separate phases:** `F-03` (SQLite connection reuse), `F-04` (`compare_traffic_attribution()` read snapshot), and `F-10` (`Topology.tsx` decomposition).

### Before-and-After Coverage (Sandboxed Python 3.12, `.coveragerc` branch mode)

| Module | Before | After | Delta |
| --- | ---: | ---: | ---: |
| `src/discovery.py` | 12.7% | 100.0% | +87.3 pp |
| `src/enrichment.py` | 24.6% | 100.0% | +75.4 pp |
| `src/capture.py` | 54.5% | 83.3% | +28.8 pp |
| `src/main.py` | 38.1% | 62.3% | +24.2 pp |
| `src/monitor.py` | 63.1% | 75.4% | +12.3 pp |
| `src/network.py` | 100.0% | 100.0% | 0.0 pp (strict validation added) |
| **Total (`src/`)** | **78.1%** | **87.7%** | **+9.6 pp** |

---

## Autonomous Milestones Status (2026-12-30)

- **Fixed `F-03` (detection paths) & `F-04`:** Added optional caller-owned `connection=None` to `alerts.py` helpers (`create_alert`, `record_resolved_scan_event`, `resolve_alert`); wrapped `detect_device_changes()`, `detect_network_conditions()`, and `evaluate_traffic()` alert writes in single transactions; wrapped `compare_traffic_attribution()` in a read-only `BEGIN` snapshot. Measured via `benchmarks/detection_queries.py`: `evaluate_scan()` dropped from 115.252 ms to 5.224 ms (−95.5%), `evaluate_traffic()` from 8.811 ms to 3.625 ms (−58.9%), and `compare_traffic_attribution()` from 1.993 ms to 1.505 ms (−24.5%).
- **Fixed `F-10`:** Extracted `frontend/src/components/topology/deviceClassification.ts` and `TopologyNodes.tsx` from `Topology.tsx` with zero behavioral changes.
- **Added `tests/test_transactions.py`:** Atomic rollback regression on mid-loop failure, caller-owned connection preservation, and `readiness.py` naive/future/missing-DB edge cases (`readiness.py` reached 100.0% coverage; total `src/` reached **87.9%** across 97 tests).

---

## Prioritized Implementation Roadmap (Remaining)

1. **Optional API route connection reuse (`F-03` minor remainder):** `api.py` routes still perform separate existence checks and reads; low priority since local reads are already fast and covered at 100%.
2. **Release gates (separate approval required):** Run hosted Windows CI on the candidate commit and execute the authorized live smoke test per [docs/release-readiness.md](release-readiness.md).
