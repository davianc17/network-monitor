# Native Windows Deployment Guide

This guide describes how to install, configure, run, stop, and troubleshoot
**Network Monitor** natively on Windows for the v1.0.0 release target.

> [!NOTE]
> Network Monitor collects packets directly from a host Windows network adapter
> using Npcap and Windows IP Helper APIs. Native Windows execution is the v1.0.0
> deployment target. Do not assume a container can observe host LAN traffic.

## Architecture Overview

```mermaid
flowchart LR
    Collector["Collector Service\n(src/main.py --service)"] -->|Writes telemetry| DB[("SQLite Database\n(WAL mode)")]
    API["FastAPI REST API\n(127.0.0.1:8000)"] -->|Reads & updates labels/acks| DB
    Dashboard["React Dashboard\n(Vite build / dev server)"] -->|HTTP JSON /api| API
    Npcap["Npcap + Windows IP Helper"] --- Collector
```

- **Collector (`src/main.py --service`):** Runs concurrent active ICMP/ARP
  discovery and passive Scapy/Npcap packet capture. Uses Windows IP Helper for
  monitoring-generated echo attribution in service mode.
- **API (`src/api.py` via Uvicorn):** Loopback-only FastAPI server with no
  built-in authentication. Exposes read telemetry, asset labeling, alert
  acknowledgment, and independent liveness/readiness/freshness endpoints.
- **Frontend (`frontend/`):** Static React/TypeScript SPA built with Vite.
  Connects to `VITE_API_URL` (defaults to `http://127.0.0.1:8000/api`).

## Prerequisites

- **Operating System:** Windows 10 or Windows 11 (x64)
- **Python:** CPython 3.12 (`requirements-ci.txt` is hash-locked for Windows
  x64 / CPython 3.12)
- **Node.js & npm:** Node.js `26.15.1` (verified pin in `.github/workflows/ci.yml`
  with npm `11.21.3`).
  On PowerShell, invoke **`npm.cmd`** instead of `npm` if execution policies
  block `npm.ps1`. Do not weaken Windows PowerShell security policies.
- **Npcap:** Required for passive packet capture via Scapy. Install from the
  official Npcap distribution with **WinPcap API-compatible Mode** enabled if
  required by your environment.
- **Network Authorization:** Monitor only networks you own or are explicitly
  authorized to test.

## Installation

Open PowerShell in the repository root.

### 1. Create a Python virtual environment

```powershell
python -m venv .venv\release
& .venv\release\Scripts\python.exe -m pip install --upgrade pip
& .venv\release\Scripts\python.exe -m pip install --require-hashes -r requirements-ci.txt
& .venv\release\Scripts\python.exe -m pip check
```

If you need a minimal runtime-only environment without lint/audit tools, install
`requirements.txt` instead, and verify consistency with `pip check`.

### 2. Install and build the frontend

```powershell
Push-Location frontend
npm.cmd ci
npm.cmd run lint -- src
npm.cmd run build
Pop-Location
```

The production static bundle is written to `frontend/dist/`.

To target a non-default loopback API address at build time, set `VITE_API_URL`
before running `npm.cmd run build`:

```powershell
$env:VITE_API_URL = "http://127.0.0.1:8000/api"
Push-Location frontend
npm.cmd run build
Pop-Location
```

`VITE_API_URL` is embedded during the Vite build; changing it requires
rebuilding `frontend/dist/`.

## Permissions and Security

- **Non-elevated operation:** Prefer running without Administrator privileges
  when your Npcap installation policy allows non-admin adapter capture.
- **Loopback binding:** `src/config.py` validates that `api.host` and every
  entry in `api.allowed_origins` are loopback HTTP(S) addresses (`127.0.0.1`,
  `::1`, or `localhost`). The API does not provide authentication and must not
  be exposed to untrusted networks.
- **PowerShell policy:** Always use `npm.cmd` rather than loosening
  `ExecutionPolicy`.
- **Single collector per subnet:** Do not run multiple Network Monitor
  collector instances simultaneously against the same subnet.

## Configuration

### Environment Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `NETWORK_MONITOR_DB` | Repository `data/` SQLite file | Override SQLite database path. Always use an absolute path outside `data/` for testing and smoke checks. |
| `NETWORK_MONITOR_CONFIG` | Built-in defaults | Path to an optional TOML configuration file, validated at startup. |
| `VITE_API_URL` | `http://127.0.0.1:8000/api` | API base URL used by the frontend (read at Vite dev/build time). |

Share the same `NETWORK_MONITOR_DB` and `NETWORK_MONITOR_CONFIG` across the
collector and API processes so readiness and freshness thresholds match.

### Optional External TOML Configuration

Only specify sections and keys you need to override; omitted values fall back
to built-in defaults defined in `src/config.py`. Unknown sections or keys fail
startup validation.

```toml
[discovery]
scan_interval = 60          # minimum 10 seconds
max_workers = 32            # 1..64
ping_timeout_ms = 1000
resolve_names = false
hostname_workers = 8        # 1..64

[capture]
duration_seconds = 30       # 1..3600
history_limit = 20
flow_display_limit = 20

[active_detection]
latency_threshold_ms = 150.0
latency_confirmation_scans = 3
latency_recovery_scans = 2
unresponsive_confirmation_scans = 3
responsive_recovery_scans = 2

[passive_detection]
min_baseline_captures = 10
max_baseline_captures = 30
spike_multiplier = 3.0
mad_multiplier = 6.0
confirmation_captures = 2
recovery_captures = 3
min_bandwidth_mbps = 1.0
min_packet_rate = 100.0
min_outbound_mbps = 0.5
min_flow_rate = 2.0
min_duration_ratio = 0.8
max_duration_ratio = 1.2

[service]
retry_delay_seconds = 5
health_check_interval_seconds = 1
database_timeout_seconds = 30.0
shutdown_timeout_seconds = 35   # 1..300

[api]
host = "127.0.0.1"              # loopback only
port = 8000                     # 1..65535
allowed_origins = ["http://127.0.0.1:5173", "http://localhost:5173"]
max_query_limit = 500
```

Configuration changes require restarting the affected processes. Explicit CLI
flags on `src/main.py` take precedence over TOML values for scan interval,
worker count, capture duration, and supported hostname-resolution options.

## Database Management and Retention

- SQLite is configured with WAL journaling, foreign keys, and busy timeouts.
- Never delete, reset, or run automated tests against the operational database.
- Set `NETWORK_MONITOR_DB` to an isolated path for validation and rehearsals.
- **Retention is currently unlimited.** Plan disk space accordingly for
  long-running deployments.
- Inspect age-eligible and protected rows without deleting data:

```powershell
$env:PYTHONPATH = "src"
& .venv\release\Scripts\python.exe -B -m retention --database $env:NETWORK_MONITOR_DB --scan-days 30 --capture-days 30
```

- Rehearse SQLite online backup and restore on synthetic data:

```powershell
$rehearsal = Join-Path ([IO.Path]::GetTempPath()) ("network-monitor-restore-{0}" -f [guid]::NewGuid())
$env:PYTHONPATH = "src"
& .venv\release\Scripts\python.exe -B -m scripts.restore_rehearsal --directory $rehearsal
```

## Startup

### Option A: Development launcher (`run.py`)

Starts the collector service, Uvicorn API (with `--reload`), and Vite dev
server in separate process groups, forwarding `NETWORK_MONITOR_CONFIG` and
`NETWORK_MONITOR_DB` and binding the API to `[api].host` and `[api].port`:

```powershell
& .venv\release\Scripts\python.exe run.py
```

Default URLs:
- Dashboard: `http://127.0.0.1:5173`
- API: `http://127.0.0.1:8000`
- API Docs: `http://127.0.0.1:8000/docs`

### Option B: Separate processes (recommended for controlled operations)

Run each component in its own PowerShell terminal with the same
`NETWORK_MONITOR_DB` and `NETWORK_MONITOR_CONFIG`:

1. **API (without `--reload`):**

```powershell
& .venv\release\Scripts\python.exe -m uvicorn api:app --app-dir src --host 127.0.0.1 --port 8000
```

2. **Collector service (only when authorized to monitor the active subnet):**

```powershell
& .venv\release\Scripts\python.exe -u src/main.py --service
```

3. **Frontend preview server (or serve `frontend/dist/` from a local static
   HTTP server bound to `127.0.0.1`):**

```powershell
Push-Location frontend
npm.cmd run preview -- --host 127.0.0.1 --port 5173 --strictPort
Pop-Location
```

> [!IMPORTANT]
> If you serve the frontend on a different loopback port (for example,
> `http://127.0.0.1:5174`), add that origin to `[api].allowed_origins` in your
> TOML configuration and restart the API.

## Health and Readiness Checks

| Endpoint | Meaning |
| --- | --- |
| `GET /api/live` | API process is responding (`{"status": "alive"}`). |
| `GET /api/ready` | Database transport and required schema are available, or HTTP `503`. |
| `GET /api/status` | Combined liveness, readiness, version, and independent active/passive freshness (`fresh`, `stale`, `starting`, `unavailable`). |
| `GET /api/health` | Legacy database connectivity check (`SELECT 1`), preserved for existing clients. |

Quick verification in PowerShell:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/live
Invoke-RestMethod http://127.0.0.1:8000/api/ready
Invoke-RestMethod http://127.0.0.1:8000/api/status | ConvertTo-Json -Depth 4
```

Readiness probes use read-only SQLite connections and do not create a missing
database file. On a fresh empty database, `/api/status` reports `starting`
during the initial startup window before transitioning to `unavailable` if no
collector writes telemetry.

## Shutdown

- Press `Ctrl+C` in the launcher or in each individual terminal.
- `run.py` also handles Windows `Ctrl+Break` and sends `CTRL_BREAK_EVENT` to
  all child process groups.
- Default service shutdown wait is `service.shutdown_timeout_seconds` (35 s).
  The launcher (`run.py`) allows an additional 5 seconds (`shutdown_timeout_seconds + 5`,
  40 s default total) before requesting forced termination via
  `taskkill /PID <pid> /T /F` and returning a non-zero exit code.
- Canceled partial captures are discarded so they do not skew baselines.
- Confirm no stray Python or Node processes from the session remain running.

## Troubleshooting

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| `npm.ps1 cannot be loaded because running scripts is disabled` | PowerShell script execution policy | Use `npm.cmd` instead of `npm`. Do not weaken execution policies. |
| Dashboard shows `API unavailable` | API process stopped, wrong port, or `VITE_API_URL` mismatch | Confirm API is listening on the configured loopback port and rebuild/restart frontend if `VITE_API_URL` changed. |
| Dashboard shows `Storage unavailable` | Missing/unreadable database path or incomplete schema | Check `NETWORK_MONITOR_DB` permissions, confirm disk access, and restart the API or initialize via the collector. |
| Browser console reports CORS error | Frontend origin missing from `[api].allowed_origins` | Add the exact loopback origin (scheme, host, port) to TOML `[api].allowed_origins` and restart the API. |
| Passive capture fails or captures 0 packets | Npcap missing, adapter permissions restricted, or wrong adapter selected | Verify Npcap installation and non-admin policy. Confirm the expected adapter before starting `--service`. |
| Shutdown hangs briefly before exiting | Idle Npcap capture or blocked native DNS call | Wait up to `service.shutdown_timeout_seconds` (35 s default; launcher waits an additional 5 s, 40 s default total). Forced stop is a last resort. |
| `Invalid Network Monitor config ...` at startup | Unknown TOML key, wrong type, or non-loopback API/CORS value | Validate section/key names and ranges against `src/config.py`. |

## Known Limitations

- Switched Ethernet capture sees only adapter-visible traffic, not all traffic
  across the network.
- ICMP failure does not prove a device is offline; ARP entries may be stale;
  MAC addresses can be randomized.
- Topology visualizes logical discovery-group membership, not verified physical
  cabling or switch links.
- Statistical anomalies do not prove malicious activity. Raw metrics drive
  passive alerts; adjusted metrics remain comparison-only.
- Retention is unlimited; periodic disk-space monitoring is required.
- The API lacks authentication and is strictly scoped to loopback access.
- Fresh dependency installation and controlled live Windows/Npcap acceptance
  completed on the development host (`aa122db`). Independent clean-machine
  installation and broader hardware compatibility have not been validated and
  remain tracked in [release-readiness.md](release-readiness.md).
