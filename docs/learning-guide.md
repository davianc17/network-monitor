# Network Monitor — Developer Learning Guide

A source-grounded guide to understanding how Network Monitor works end to end, **why** each engineering decision was made, and how to safely modify and extend the system.

> **Prerequisite:** Read [AGENTS.md](../AGENTS.md) for canonical engineering rules and [docs/architecture-audit.md](architecture-audit.md) for known issues and refactoring opportunities.

---

## 1. High-Level Architecture

Network Monitor splits work into three cooperating runtime processes (started together by `run.py`, or individually):

1. **Collector (`src/main.py --service`)**: Discovers hosts on the local IPv4 subnet (active) and captures visible adapter packets (passive), persisting telemetry and alerts into SQLite.
2. **API (`uvicorn api:app --app-dir src`)**: Serves read-only telemetry, health/readiness probes, and two narrow mutations (asset labeling, alert acknowledgment) over loopback HTTP.
3. **Dashboard (`frontend/`)**: React + TypeScript SPA polling the API via TanStack Query.

```mermaid
flowchart LR
    subgraph OS["Windows Host / Authorized Subnet"]
        NET["Local Adapter\n(ipconfig / arp -a / Npcap)"]
        ICMP["iphlpapi.dll\n(IcmpSendEcho2Ex)"]
    end

    subgraph Collector["Collector Process (src/main.py --service)"]
        AW["ActiveMonitor Thread\n(monitor.py + scanner.py +\ndiscovery.py + enrichment.py)"]
        PW["PassiveMonitor Thread\n(capture.py)"]
        PR["ProbeRegistry\n(in-memory Lock)"]
        DET["Detection\n(detection.py +\ntraffic_detection.py)"]
    end

    DB[("SQLite WAL\ndata/network_monitor.db")]
    API["FastAPI\n(src/api.py + repository.py +\nreadiness.py)"]
    UI["React Dashboard\n(frontend/src/pages/*)"]

    NET <--> AW
    ICMP <--> AW
    AW -- "register token" --> PR
    PR -- "match packet" --> PW
    NET --> PW
    AW --> DET
    PW --> DET
    DET --> DB
    AW --> DB
    PW --> DB
    DB <--> API
    API <--> UI
```

**Why SQLite as the coordination boundary?**
A single local WAL-mode SQLite file lets the collector and API run as independent OS processes without introducing Redis, PostgreSQL, or a message broker. The tradeoff is single-host scale and needing explicit busy timeouts, `BEGIN IMMEDIATE` migrations, and careful read-only probing in `readiness.py`.

---

## 2. Annotated Repository Structure

```text
network-monitor/
├── run.py                          # Dev launcher: starts Monitor, API, Frontend + Ctrl+Break cleanup
├── requirements.txt                # Flexible runtime dependencies
├── requirements-dev.txt            # Flexible test dependencies (coverage, httpx)
├── requirements-ci.txt             # SHA-pinned Windows x64 / Python 3.12 lockfile
├── .coveragerc                     # Branch coverage config targeting src/
├── .github/workflows/ci.yml        # SHA-pinned Windows backend + frontend CI jobs
├── .agents/skills/                 # Project-local reusable AI agent skills (SKILL.md)
├── src/
│   ├── main.py                     # CLI argument parsing, logging setup, mode dispatch
│   ├── config.py                   # Frozen dataclass config, optional TOML loading & validation
│   ├── models.py / device.py       # Data structures: PingResult, Device
│   ├── network_config.py           # ipconfig parser & active adapter selection
│   ├── network.py                  # Bitwise IPv4 network/broadcast/host calculations
│   ├── scanner.py                  # Concurrent ping subprocesses + stop_event support
│   ├── discovery.py                # Dynamic ARP table parsing & ping/ARP merge
│   ├── enrichment.py               # Local MAC lookup, LAA check, manuf OUI, reverse DNS
│   ├── capture.py                  # Scapy sniff(), protocol classifier, 5-tuple flow accounting
│   ├── windows_probe.py            # Isolated ctypes wrapper for iphlpapi.dll IcmpSendEcho2Ex
│   ├── probe_attribution.py        # Thread-safe bounded token registry & packet matcher
│   ├── database.py                 # SQLite connections, WAL, scans/ping/device tables, migrations
│   ├── traffic_database.py         # traffic_captures, protocols, flows, attribution tables
│   ├── assets.py                   # Persistent asset registry keyed by (network_scope, mac)
│   ├── alerts.py                   # Persistent alert lifecycle & idempotent device-change writer
│   ├── detection.py                # Active rules: NEW_DEVICE, MAC_CHANGED, latency, reachability
│   ├── traffic_detection.py        # Passive median/MAD detection + comparison-only adjusted path
│   ├── monitor.py                  # Single-scan pipeline (run_scan) & legacy --monitor loop
│   ├── service.py                  # MonitoringService: ActiveMonitor + PassiveMonitor threads
│   ├── repository.py               # Read-oriented SQL query layer for FastAPI
│   ├── readiness.py                # Liveness/readiness schema probes & cadence-aware freshness
│   ├── retention.py                # Read-only retention preview CLI protecting detection evidence
│   └── api.py                      # FastAPI app, lifespan init, CORS, REST endpoints
├── frontend/src/
│   ├── App.tsx                     # Lazy-loaded routes (Overview, Devices, Topology, Traffic, Events, History)
│   ├── components/                 # Layout, MetricCard, StatusBadge
│   ├── lib/                        # api.ts (fetch wrapper), types.ts, format.ts
│   └── pages/                      # Route views using TanStack Query, Recharts, React Flow
├── tests/                          # 73 offline unittest cases + db_support.py, packet_support.py
├── scripts/
│   ├── offline_smoke.py            # End-to-end synthetic smoke check on a new SQLite file
│   └── restore_rehearsal.py        # Synthetic SQLite online backup/restore verification
├── benchmarks/
│   └── packet_accounting.py        # Repeatable offline raw vs. attributed frame replay benchmark
└── docs/
    ├── architecture-audit.md       # Prioritized engineering audit & roadmap
    ├── benchmarks.md               # Append-only verified measurement history
    ├── handoff.md                  # Current branch/worktree status & next gates
    └── release-readiness.md        # Health semantics, smoke/live runbooks, v1.0 checklist
```

---

## 3. Application Startup and Shutdown Sequences

### Startup (`run.py` → `MonitoringService`)

```mermaid
sequenceDiagram
    participant U as User / Terminal
    participant R as run.py
    participant M as src/main.py --service
    participant S as MonitoringService
    participant DB as SQLite WAL

    U->>R: python run.py
    R->>M: Popen(CREATE_NEW_PROCESS_GROUP)
    R->>U: Starts API (uvicorn) and Frontend (vite)
    M->>DB: initialize_database / traffic / assets / alerts
    M->>S: run_service() -> service.start()
    S->>DB: configure_database() (PRAGMA journal_mode=WAL)
    S->>S: Init ProbeRegistry + WindowsEchoSender (fallback on error)
    S->>S: Spawn ActiveMonitor and PassiveMonitor threads
```

**Why `CREATE_NEW_PROCESS_GROUP`?**
On Windows, `CTRL_BREAK_EVENT` can only be targeted cleanly at a process group created with `CREATE_NEW_PROCESS_GROUP`. Without it, `run.py` could not trigger graceful child cleanup without killing the entire parent terminal.

### Shutdown (Bounded Join + Fallback)

1. `run.py` catches `KeyboardInterrupt` or `SIGBREAK` and sends `CTRL_BREAK_EVENT` to each live child.
2. `MonitoringService` sets `self.stop_event`, waking `stop_event.wait(...)` loops immediately.
3. `scanner.py` skips queued probes once `stop_event.is_set()`.
4. `capture.py` passes `stop_filter=lambda _: stop_event.is_set()` to Scapy `sniff()`. If a capture was interrupted mid-window, `capture_traffic()` returns `None` so partial data never enters the statistical baseline.
5. `service.stop()` joins both worker threads against a single shared deadline (`CONFIG.service.shutdown_timeout_seconds`, default 35 s).
6. If any child still ignores shutdown past `shutdown_timeout_seconds + 5`, `run.py` invokes `taskkill /PID ... /T /F` and returns exit code `1`.

---

## 4. Active Discovery Pipeline (Subnet → SQLite)

Trace of `monitor.run_scan()`:

1. **Adapter discovery (`network_config.py`)**: Runs `ipconfig` (10 s timeout) and returns the first adapter containing `ip`, `subnet mask`, and `default gateway`.
2. **Subnet calculation (`network.py`)**:
   - `calculate_network_address`: bitwise `ip & mask` (zeroes host bits).
   - `calculate_broadcast_address`: `network | (mask ^ 255)` (sets host bits to `1`).
   - `generate_host_addresses`: converts both to 32-bit integers and iterates `[network + 1, broadcast - 1]`.
   - For `192.0.2.10/24` (`255.255.255.0`), this yields `192.0.2.1` through `192.0.2.254` (254 usable addresses).
3. **Concurrent probing (`scanner.py`)**: Submits every IP to a `ThreadPoolExecutor(max_workers=max_workers)`.
   - In standalone mode, `ping_host()` runs `ping -n 1 -w <ms> <ip>` and parses `TTL=` and `time[=<]<n>ms`.
   - In service mode, `probe_for_adapter()` injects a tagged `WindowsEchoSender` probe (falling back to `ping_host` if unavailable).
   - Because ICMP I/O is mostly wait time, threads overlap network RTTs efficiently despite Python's GIL.
4. **ARP correlation (`discovery.py`)**: Runs `arp -a`, selects the `Interface: <local_ip>` block, keeps only `dynamic` entries with valid MAC syntax, and merges `responsive_ips | set(arp_table)`. Hosts that block ICMP often still appear in ARP!
5. **Enrichment (`enrichment.py`)**:
   - Sets `is_local = (device.ip == local_ip)` and resolves the local MAC.
   - Checks the **Locally Administered Address (LAA)** bit: `int(first_octet, 16) & 0x02`. Randomized/virtual MACs set bit 1 of the first byte, so manufacturer OUI lookup is intentionally skipped for them (otherwise `manuf` would mislead).
   - Runs optional reverse DNS (`socket.gethostbyaddr`) in a thread pool when `resolve_names=True`.
6. **Persistence & detection**: `save_scan()` writes `scans`, `ping_observations`, and `device_observations` inside one transaction. Then `update_assets()` upserts into `assets` using `ON CONFLICT(network_scope, mac_address) DO UPDATE ... WHERE excluded.last_scan_id > assets.last_scan_id` (preventing replay from inflating `observations`). Finally, `evaluate_scan()` evaluates active rules.

---

## 5. Passive Packet Capture Pipeline (Frame → Flows)

Trace of `capture.capture_traffic()` → `process_packet()`:

1. **Interface lookup**: Matches `conf.ifaces.values()` by `interface.ip == local_ip`.
2. **Capture**: Calls Scapy `sniff(iface=..., timeout=duration, prn=observe, stop_filter=..., store=False)`.
   - **Why `store=False`?** Retaining every raw packet in RAM causes unbounded memory growth and risks exposing packet payloads. Only aggregate counters are kept.
3. **Protocol classification (`classify_protocol`)**: Checks layers from most-specific to least-specific: `DNS` → `ARP` → `ICMP` → `TCP` → `UDP` → `IPv6 Other` → `IPv4 Other` → `Other`. Notice why `DNS` is checked before `UDP`/`TCP`: DNS runs *on top of* UDP/TCP, so checking `UDP` first would hide DNS traffic.
4. **Directional byte accounting**: Compares Ethernet `src`/`dst` MAC against `local_mac`:
   - `src == local_mac` → `outbound_bytes`
   - `dst == local_mac` → `inbound_bytes`
   - Otherwise (broadcast/multicast/other) → `other_bytes`
5. **5-tuple directional flows**: For IP/IPv6 packets, builds `(src_ip, dst_ip, src_port, dst_port, transport)` (ports `0` for non-TCP/UDP). Flows are *directional* (`A → B` is separate from `B → A`), not bidirectional sessions.
6. **Persistence (`traffic_database.py`)**: Atomically inserts `traffic_captures`, `traffic_protocols`, `traffic_flows`, and (when attribution ran) `traffic_attribution`.

---

## 6. Scanner-Generated Traffic Attribution & Thread Safety

Active scans inject ICMP echo traffic directly into the passive capture window. To *measure* that self-generated noise without losing raw fidelity, service mode uses a **tagged probe registry**:

1. **Before sending (`windows_probe.py` → `probe_attribution.py`)**: `ProbeRegistry.register()` acquires `self._lock`, sweeps expired tokens, checks `len(self._probes) < capacity` (default 1024), generates a 32-byte cryptographically random token (`secrets.token_bytes(32)`), and stores `Probe(adapter_id, source, target, expires_at)`.
   - **Why register before sending?** The `PassiveMonitor` thread can observe the outgoing packet microseconds after `IcmpSendEcho2Ex` puts it on the wire.
2. **Sending (`windows_probe.py`)**: Calls Windows `iphlpapi.dll` `IcmpSendEcho2Ex` with the 32-byte token as the ICMP echo payload. Reads `(Address, Status, RoundTripTime)` from the first three DWORDs of the reply buffer and closes the handle in `finally`.
3. **Matching (`probe_attribution.py`)**: `matches(packet, adapter_id)` runs on the `PassiveMonitor` thread and verifies:
   - Link layer is native IPv4 or Ethernet (optionally with `Dot1Q` VLAN tags).
   - IPv4, protocol `1` (ICMP), unfragmented (`not frag and not flags.MF`).
   - ICMP echo request (`type=8`) or reply (`type=0`) with `code=0`.
   - Exact IP length: `ihl * 4 + 8 + TOKEN_SIZE` (strips trailing Ethernet padding automatically).
   - Token exists in `self._probes`, is unexpired, and `(adapter_id, source, target)` matches (swapping `src`/`dst` for echo replies).
4. **Comparison-only accounting**: Every packet **still** increments raw totals. Only matched packets also increment `stats.attribution`. In `traffic_attribution`, `matched_only_flows` counts flows where `attribution.flows[flow] == stats.flows[flow]` — mixed flows (containing both probe and ordinary packets) stay visible in adjusted flow counts.

---

## 7. Statistical Anomaly Detection (Worked Example)

### Why Median + Scaled MAD instead of Mean + Standard Deviation?
Network traffic is heavily skewed and bursty. A single huge spike inflates both the **mean** and **standard deviation**, making the detector blind to subsequent moderate anomalies. The **median** and **Median Absolute Deviation (MAD)** are *robust estimators* with a 50% breakdown point: up to half the baseline can be outliers before the median breaks.

In `src/traffic_detection.py`:

$$\text{MAD} = \text{median}_i \left(|x_i - \text{median}(x)|\right)$$

$$\text{robust\_deviation} = 1.4826 \times \text{MAD}$$

$$\text{threshold} = \max\Big(\text{min\_threshold},\; \text{median}(x) \times \text{spike\_multiplier},\; \text{median}(x) + \text{mad\_multiplier} \times \text{robust\_deviation}\Big)$$

The constant **1.4826** scales MAD to match the standard deviation of a normal distribution.

### Worked Numerical Example (`PACKET_RATE_SPIKE`)

Suppose the preceding 10 comparable captures (excluding the current capture!) have packet rates (packets/sec):

`[10, 12, 11, 13, 12, 11, 12, 14, 12, 13]`

1. Sort: `[10, 11, 11, 12, 12, 12, 12, 13, 13, 14]`
2. **Baseline median**: average of 5th and 6th values = `(12 + 12) / 2 = 12.0 pps`.
3. Absolute deviations from 12.0: `[2, 1, 1, 0, 0, 0, 0, 1, 1, 2]` → sorted `[0, 0, 0, 0, 1, 1, 1, 1, 2, 2]`.
4. **MAD**: `(1 + 1) / 2 = 1.0 pps`.
5. **Scaled deviation**: `1.4826 × 1.0 = 1.4826 pps`.
6. With default config (`min_packet_rate=100.0`, `spike_multiplier=3.0`, `mad_multiplier=6.0`):
   - Floor: `100.0`
   - Multiplier term: `12.0 × 3.0 = 36.0`
   - MAD term: `12.0 + 6.0 × 1.4826 = 20.8956`
   - **Threshold** = `max(100.0, 36.0, 20.8956) = 100.0 pps`.
7. Now imagine a quiet capture suddenly jumps to **150.0 pps**:
   - Capture N: `150.0 > 100.0` → anomalous (1/2) — logs *"awaiting confirmation"*, no alert opened yet.
   - Capture N+1: `150.0 > 100.0` → anomalous (2/2) → **alert confirmed and opened** (`status='open'`).
   - Captures N+2, N+3, N+4: `12.0 <= 100.0` → 3 consecutive normal captures → **alert resolved** (`status='resolved'`), preserving `acknowledged_at`.

### Why Hysteresis & Replay Safety?
- **Confirmation (2) and recovery (3)** prevent alert flapping on single noisy windows.
- **Replay safety**: `create_alert()` uses `ON CONFLICT(source, rule, subject) WHERE status = 'open' DO UPDATE ... WHERE excluded.scan_id > alerts.scan_id` (or `capture_id > alerts.capture_id`). Reevaluating an old scan/capture cannot inflate `occurrences`.
- **Device-change events**: `record_resolved_scan_event()` uses `INSERT ... SELECT ... WHERE NOT EXISTS` to write `NEW_DEVICE` and `MAC_CHANGED` directly as resolved events at most once per `(rule, subject, scan_id)`.

---

## 8. Database Relationships and Transactions

```mermaid
erDiagram
    scans ||--o{ ping_observations : "has"
    scans ||--o{ device_observations : "has"
    scans ||--o{ assets : "last_scan_id"
    scans ||--o{ alerts : "active evidence"

    traffic_captures ||--o{ traffic_protocols : "has (CASCADE)"
    traffic_captures ||--o{ traffic_flows : "has (CASCADE)"
    traffic_captures ||--o| traffic_attribution : "optional (CASCADE)"
    traffic_captures ||--o{ alerts : "passive evidence"
```

- **WAL mode (`PRAGMA journal_mode = WAL`)**: Allows concurrent API readers while the collector writes. `PRAGMA synchronous = NORMAL` balances durability and write speed.
- **Foreign keys**: Enabled on every connection (`PRAGMA foreign_keys = ON`) because SQLite disables them by default per connection.
- **Partial unique index (`idx_open_alert`)**: `UNIQUE ON alerts(source, rule, subject) WHERE status = 'open'` enforces at most one open alert per rule/subject while allowing unlimited historical resolved alerts.
- **Check constraint on `alerts`**: Enforces XOR evidence — active alerts must have `scan_id` only; passive alerts must have `capture_id` only.
- **Additive cadence migrations (`add_cadence_column`)**: Uses `BEGIN IMMEDIATE` to serialize concurrent API/collector startup, checks `PRAGMA table_info`, and adds nullable `scheduled_interval_seconds` / `scheduled_duration_seconds` without modifying historical rows.

---

## 9. Request Walkthrough: React → FastAPI → SQLite

Example: User clicks **Acknowledge** on an alert in [frontend/src/pages/Alerts.tsx](file:///c:/Users/dcabr/network-monitor/frontend/src/pages/Alerts.tsx):

1. `useMutation` calls `api.acknowledge(event.id)` in [frontend/src/lib/api.ts](file:///c:/Users/dcabr/network-monitor/frontend/src/lib/api.ts).
2. Browser sends `PATCH http://127.0.0.1:8000/api/alerts/{id}/acknowledge` (allowed by CORS `allow_methods=["GET", "PATCH"]` for loopback origins).
3. FastAPI matches `acknowledge(alert_id: int)` in [src/api.py](file:///c:/Users/dcabr/network-monitor/src/api.py#L326-L336), validating `alert_id` as an integer.
4. `get_alert(alert_id)` checks existence via `repository.fetch_one()` (returns `404` if missing).
5. `alerts.acknowledge_alert(alert_id)` executes `UPDATE alerts SET acknowledged_at = ? WHERE id = ? AND acknowledged_at IS NULL` inside a transaction (idempotent: acknowledging twice never overwrites the original timestamp).
6. API returns the updated alert JSON.
7. `onSuccess` calls `queryClient.invalidateQueries` for `['alerts']` and `['overview']`, triggering fresh background refetches so both the list and metric cards stay in sync.

---

## 10. Configuration Precedence and Telemetry Freshness

### Precedence (Highest → Lowest)
1. **Explicit CLI flags** (`--interval`, `--duration`, `--workers`, `--resolve-names` / `--no-resolve-names`)
2. **External TOML file** pointed to by `NETWORK_MONITOR_CONFIG` (validated strictly at startup: unknown sections/keys, non-loopback `api.host`, invalid ranges fail immediately)
3. **Built-in defaults** in `src/config.py` frozen dataclasses

`NETWORK_MONITOR_DB` independently selects the SQLite path (default `data/network_monitor.db`).

### Effective Cadence & Freshness (`src/readiness.py`)
`GET /api/status` separates **liveness** (process responds), **readiness** (read-only schema probe across all 9 tables succeeded within 1 s), and **collection freshness**:

- Each active scan stores `scheduled_interval_seconds`; each capture stores `scheduled_duration_seconds` (including CLI overrides).
- Older rows without recorded cadence fall back to `CONFIG.discovery.scan_interval` / `CONFIG.capture.duration_seconds`.
- Allowed age window: `window = interval * 2 + max(10, CONFIG.service.retry_delay_seconds)`.
- States: `starting` (empty DB within window), `fresh` (age ≤ window), `stale` (age > window), `unavailable` (missing/corrupt DB, future timestamp > 10 s skew, or empty DB past window).

---

## 11. Error Handling and Failure Modes

In `src/service.py`, `is_recoverable(error)` classifies exceptions:
- **Recoverable (retry after `retry_delay_seconds`)**: `CollectionUnavailable` (no adapter), `OSError`, `subprocess.SubprocessError`, `Scapy_Exception`, and transient SQLite `SQLITE_BUSY` / `SQLITE_LOCKED`.
- **Fatal (signal sibling, exit nonzero)**: Schema errors, constraint failures, `AssertionError`, `KeyError`, or unexpected programming bugs.
- **Attribution degradation**: Any `OSError`/`RuntimeError` from `WindowsEchoSender` calls `disable_attribution()` once (guarded by `attribution_lock`), returning the service to ordinary `ping` and raw-only telemetry for the rest of the run.
- **Known uninterruptible calls**: Blocked Npcap driver reads or system `gethostbyaddr` calls cannot be force-interrupted from Python; the bounded join and launcher `taskkill` fallback handle those cases.

---

## 12. Testing, CI, and Benchmarking Methodology

- **Offline unit suite (`tests/`)**: 93 `unittest` cases (updated from 73 after Phase 1) using `tests/db_support.py` (temp SQLite files) and `tests/packet_support.py` (synthetic Scapy frames). No live traffic, no touching `data/`.
- **Coverage (`.coveragerc`)**: Tracks both **statement** and **branch** coverage across `src/`. Phase 1 lifted combined coverage from **78.1%** to **87.7%** (92/93 passed in the Windows sandbox; `test_native_handle_can_be_opened_without_sending` hits `WinError 5` inside the sandbox due to restricted `IcmpCreateFile` access).
- **CI (`.github/workflows/ci.yml`)**: Runs on `windows-2025` with SHA-pinned actions, `contents: read`, hash-locked `requirements-ci.txt`, Ruff correctness rules (`E9,F63,F7,F82,F401`), offline smoke test, `pip_audit`, `oxlint` (0 warnings / 0 errors), `tsc -b && vite build`, and `npm audit --audit-level=high`.
- **Benchmarks (`benchmarks/packet_accounting.py`)**: Alternates `raw` and `attributed` frame-replay runs (1 warmup + 7 measured per mode) and verifies exact raw counter equality before reporting median elapsed time and overhead.

---

## 13. Key Source Files & Entry Points

| Concept | Primary File | Key Symbols |
| --- | --- | --- |
| Config & validation | `src/config.py` | `AppConfig`, `load_config()`, `CONFIG` |
| Subnet math | `src/network.py` | `calculate_network_address()`, `generate_host_addresses()` |
| Active scanning | `src/scanner.py` | `ping_host()`, `scan_network()` |
| ARP & enrichment | `src/discovery.py`, `src/enrichment.py` | `get_arp_table()`, `is_locally_administered()`, `enrich_devices()` |
| Packet capture | `src/capture.py` | `classify_protocol()`, `process_packet()`, `capture_traffic()` |
| Echo attribution | `src/probe_attribution.py`, `src/windows_probe.py` | `ProbeRegistry`, `WindowsEchoSender` |
| Persistence | `src/database.py`, `src/traffic_database.py`, `src/assets.py`, `src/alerts.py` | `get_connection()`, `add_cadence_column()`, `record_resolved_scan_event()` |
| Detection | `src/detection.py`, `src/traffic_detection.py` | `evaluate_scan()`, `calculate_threshold()`, `evaluate_traffic()` |
| Service lifecycle | `src/service.py`, `run.py` | `MonitoringService`, `is_recoverable()`, `stop_children()` |
| Health & API | `src/readiness.py`, `src/api.py`, `src/repository.py` | `telemetry_status()`, `freshness()`, `lifespan()` |

---

## 14. Recommended Source-Code Reading Order

1. `src/config.py`, `src/models.py`, `src/device.py` — understand shapes & knobs.
2. `src/network.py` → `src/network_config.py` → `src/scanner.py` → `src/discovery.py` → `src/enrichment.py`.
3. `src/database.py` → `src/assets.py` → `src/alerts.py`.
4. `src/monitor.py` → `src/detection.py`.
5. `src/capture.py` → `src/traffic_database.py` → `src/traffic_detection.py`.
6. `src/probe_attribution.py` → `src/windows_probe.py` → `src/service.py` → `run.py`.
7. `src/readiness.py` → `src/repository.py` → `src/api.py` → `src/retention.py`.
8. `frontend/src/lib/types.ts` → `lib/api.ts` → `App.tsx` → `components/Layout.tsx` → `pages/*`.

---

## 15. Five Progressive Student Exercises

1. **Beginner — IPv4 Validation & Tests (`src/network.py`)**:
   Write unit tests covering `/24`, `/30`, `/31`, `/32`, and invalid IP strings (e.g., `"999.0.0.1"`). Add strict validation without changing return values for valid inputs.
2. **Beginner–Intermediate — Close the `discovery.py` Coverage Gap**:
   Add mocked `subprocess.run` fixtures in a new `tests/test_discovery.py` testing multi-interface `arp -a` output, static vs. dynamic entries, malformed MACs, and merging ICMP-only + ARP-only hosts. Aim for >90% coverage on `discovery.py`.
3. **Intermediate — Fix the 6 `oxlint` Warnings (`Traffic.tsx` & `Topology.tsx`)**:
   Move `SortHeader` out of render, refactor `getDeviceIcon` rendering in `DeviceNodeComponent`, and move layout reset out of `useEffect`. Verify `npm.cmd run lint -- src` exits with 0 errors and 0 warnings.
4. **Intermediate–Advanced — Harden `enrichment.py` & Remove PowerShell Injection Risk**:
   Replace string interpolation in `get_local_mac()` with validated input (or reuse Scapy's adapter lookup) and add unit tests covering `is_locally_administered()` and `get_manufacturer()` fallback behavior.
5. **Advanced — Single-Transaction Connection Reuse in `detection.py`**:
   Refactor `detect_device_changes()` to accept/share a SQLite connection across `record_resolved_scan_event()` so a scan's device-change events are atomic. Write a concurrency test proving zero partial writes on simulated failure and zero regression on replay.

---

## 16. Curated Learning Resources

- **Networking & Packets:** *Computer Networking: A Top-Down Approach* (Kurose & Ross) — Ch. 1, 3, 4, 6; Scapy official documentation; RFC 792 (ICMP), RFC 826 (ARP), RFC 5737 (documentation IPs).
- **Windows Networking APIs:** Microsoft Learn documentation for `IcmpSendEcho2Ex` and `IP_ECHO_REPLY`.
- **SQLite Internals:** SQLite official docs on Write-Ahead Logging (`wal.html`), `PRAGMA foreign_keys`, Transaction Isolation, and Online Backup API.
- **Robust Statistics:** Leys et al. (2013), *"Detecting outliers: Do not use standard deviation around the mean, use absolute deviation around the median"* — the exact justification behind the `1.4826 * MAD` formula.
- **FastAPI & React:** FastAPI lifespan/CORS docs; TanStack Query docs (query invalidation & polling); React documentation on *"You Might Not Need an Effect"* (directly explains the `Topology.tsx` lint warning).
