# Network Monitor

A Python-based network discovery and security monitoring project built from the ground up to explore networking fundamentals, device discovery, and network security engineering.

## What it does

Network Monitor combines concurrent IPv4 discovery and device enrichment with
passive packet capture, a persistent device and alert history, and a local
dashboard. The Windows monitoring service can identify its own tagged ICMP
echo traffic. Raw telemetry drives passive alerts, and adjusted metrics are
available for comparison.

## Architecture

- **Windows collector** — concurrent ICMP discovery, ARP and optional
  hostname enrichment, and Scapy/Npcap capture. The service runs active and
  passive workers and persists their effective cadence with new observations.
- **SQLite and detection** — WAL-backed raw telemetry, assets, and alert
  history. Active rules track device changes and reachability. Passive
  rules use historical medians and median absolute deviation. Retention is
  unlimited by default, with a read-only preview.
- **Local API and dashboard** — FastAPI serves telemetry, alert
  acknowledgment, liveness, readiness, and freshness. A React and
  TypeScript dashboard shows devices, topology, traffic, alerts, and history.
- **Launcher** — starts the collector, API, and dashboard. Windows
  Ctrl+Break now goes through child cleanup. Fatal worker failures return a
  nonzero exit.

## Getting started on Windows

The verified development toolchain is Windows x64, Python 3.12.10, Node.js
26.15.1, and npm 11.21.3. Install [Npcap](https://npcap.com/) for live capture
with Scapy. The running account needs access to the selected Npcap adapter.
The offline tests do not capture live traffic. Fresh dependency installation
and controlled live acceptance completed on the development host; independent
clean-machine installation and broader hardware compatibility have not been
validated.

From the repository root in PowerShell:

```powershell
py -3.12 -m venv .venv/release-local
$python = ".venv/release-local/Scripts/python.exe"
& $python -m pip install --require-hashes -r requirements-ci.txt
& $python -m pip check
Push-Location frontend
npm.cmd ci
Pop-Location
& $python src/main.py --help
```

`requirements-ci.txt` pins dependency versions and distribution hashes for
Windows x64 and CPython 3.12. It includes test and audit tools.
`requirements.txt` installs flexible runtime dependencies, and
`requirements-dev.txt` adds flexible test dependencies. Fresh flexible
installs can resolve different versions from those verified in CI. Use the
lock for release verification and the checked-in npm lockfile for the dashboard.

Once authorized for the selected network, `& $python run.py` starts the
monitoring service and a loopback API and dashboard. The API has no
authentication. Keep it on loopback and avoid exposing it through a proxy or
port forwarding. See the [release checklist and smoke procedures](docs/release-readiness.md).

## Verified engineering results

- Ran seven scans and 12 captures in an earlier six-minute live service check
  and in the controlled `aa122db` live acceptance run on the development host.
  Both workers shut down cleanly, and the isolated SQLite database passed
  integrity and foreign-key checks. Adjusted telemetry showed a lower mean flow
  rate (~11% in the earlier run; −11.899% in `aa122db`), reflecting matched
  probe packets excluded from adjusted metrics rather than a reduction in
  actual network traffic. Raw metrics continued to drive alerts.
- **Final independent audit (`8d984b3`):** No release-blocking findings.
  103 backend tests passed (89.83% statement, 82.31% branch, 88.04% combined
  coverage), 14 frontend tests passed (6 Vitest files), zero `oxlint` warnings
  or errors, clean TypeScript and Vite production build, zero known dependency
  advisories at audit time, and independently verified live database counts
  and accounting invariants.
- Restored a synthetic SQLite backup and verified all 55 rows across nine
  tables, including alert acknowledgment, asset metadata committed in WAL,
  and attribution. Integrity and foreign-key checks passed.
- Reproduced all 19 frontend build files byte-for-byte across two clean
  local installs from the same lockfile and Windows toolchain.
- Benchmarked raw packet accounting (−68.7% median on `f99c7d0` vs `17351f3`)
  and passive evaluation (−41.4% median on `f99c7d0` vs `17351f3`) on
  synthetic workloads, separate from the earlier refactor connection-reuse
  benchmark.

See the [native Windows deployment guide](docs/deployment.md) for setup,
operations, and troubleshooting. Methods, historical results, limitations,
and portfolio or resume candidates are maintained in
[Engineering benchmarks and verification](docs/benchmarks.md).

## Optional configuration

Network Monitor uses built-in defaults when `NETWORK_MONITOR_CONFIG` is
unset. To override selected settings, create a TOML file such as
`network-monitor.toml`:

```toml
[discovery]
scan_interval = 75
max_workers = 16
resolve_names = false

[capture]
duration_seconds = 30

[api]
port = 8000
```

Set the path in PowerShell before launching the CLI or development stack:

```powershell
$env:NETWORK_MONITOR_CONFIG = (Resolve-Path .\network-monitor.toml).Path
python src/main.py --service
# Or start the monitor, API, and dashboard together:
python run.py
```

Settings are loaded at process startup. An explicitly configured file must
exist and contain valid settings. Omitted keys use built-in defaults.
Explicit CLI flags such as `--interval`, `--duration`, `--workers`, and
`--no-resolve-names` take precedence where supported. See
`src/config.py` for the settings and defaults for discovery, capture,
detection, service timing, SQLite timeout, and the local API.
New observations retain the effective collection cadence for freshness
checks, including CLI overrides. Historical observations without cadence
fall back to API configuration. Set `NETWORK_MONITOR_DB` to an absolute
path to select a different SQLite database.

The launcher uses the configured loopback API address and port and sets the
dashboard API URL when the address or port changes. If starting Uvicorn
directly, pass the desired loopback `--host` and `--port` to Uvicorn.
Set `VITE_API_URL` for a separately launched dashboard if the API URL changes.

## Automated tests

From the repository root in PowerShell, install the development dependencies,
run the backend suite, and print statement and branch coverage:

```powershell
python -m pip install -r requirements-dev.txt
$env:PYTHONPATH = "src"
python -m coverage run -m unittest discover -s tests -v
python -m coverage report
```

The suite uses synthetic packets, mocked network commands, and disposable
SQLite databases. FastAPI requests run in process. The coverage report covers
the backend modules in `src/`. Run `npm.cmd run build` from `frontend` to
verify the production frontend bundle separately.

### Continuous integration

[The Windows CI workflow](.github/workflows/ci.yml) runs on pull requests to
`main`, pushes to `main`, and manual dispatch. It checks the backend with
Python 3.12.10 and the frontend with Node.js 26.15.1. The backend installs a
Windows x64 dependency set with artifact hashes and checks that it satisfies
the development requirements. The frontend uses `npm ci` and the existing
lockfile.

CI runs focused Python lint, backend tests with coverage, offline smoke, frontend lint,
Vitest regression tests (`npm.cmd test`), type checking, a production build, and dependency audits. The backend audit
checks for known advisories in the pinned set. The npm audit fails on high or
critical advisories. The workflow uses read-only GitHub permissions.

To reproduce the backend CI checks on Windows from the repository root:

```powershell
python -m venv .venv\ci-local
$ciPython = ".venv\ci-local\Scripts\python.exe"
& $ciPython -m pip install --require-hashes -r requirements-ci.txt
& $ciPython -m pip install --dry-run --no-index -r requirements-dev.txt
& $ciPython -m pip check
$env:PYTHONPATH = "src"
& $ciPython -m ruff check --select E9,F63,F7,F82,F401 src tests scripts benchmarks run.py
& $ciPython -B -m coverage run -m unittest discover -s tests -v
& $ciPython -B -m coverage report
& $ciPython -m pip_audit --require-hashes --disable-pip -r requirements-ci.txt
```

For the frontend job, use `npm.cmd ci --no-audit`, `npm.cmd run lint -- src`,
`npm.cmd test`, `npm.cmd run build`, and `npm.cmd audit --audit-level=high`
from `frontend`.

## Current Limitations

Windows is required for active scanning, and adapter parsing relies on
English-language `ipconfig` output. Large subnets eagerly allocate host
lists and futures during scanning. Devices that block ICMP requests may go
undiscovered, and adapter selection uses a simplified heuristic.
Switched Ethernet packet visibility is limited to the selected adapter.
Scans and captures persist before downstream asset or alert post-processing,
so an interruption or processing failure can leave stored telemetry without
derived state. The local API is unauthenticated, storage grows without bounds
unless managed externally, and an idle capture or blocked native call can
delay shutdown.

### Monitoring-generated traffic attribution

In service mode, Windows IP Helper sends tagged IPv4 echo probes. Capture
matches requests and replies by token, adapter, and endpoint direction.
All packets still count toward raw capture totals, protocols, and flows.
A companion SQLite record holds matched totals for each measured capture.
Older and standalone captures can lack a companion record. A measured
capture can also report zero matches.

The service logs raw and adjusted rates for comparison. Adjusted thresholds
use preceding captures with comparable durations from the same adapter,
local IP, and attribution method. Passive alerts use the raw detector.
Service mode falls back to ordinary Windows ping and raw metrics if the
tagged backend fails.

Attribution covers visible, matched IPv4 echoes. ARP, DNS, ICMP errors, and
echoes that arrive after token expiry remain in the raw and adjusted
measurements when captured. An adjusted flow remains present if any of its
packets are unmatched. Capture visibility, packet loss, and Windows RTT
resolution limit what this comparison can show.

## Purpose

This project emphasizes hands-on implementation and understanding of networking fundamentals rather than relying entirely on existing networking libraries.

Intended for educational purposes and authorized network monitoring only.

## Release status

The intended `v1.0.0` release candidate passed the final independent audit of
`8d984b3` with no release-blocking findings, plus controlled live acceptance
at `aa122db` on the development host. Hosted Windows CI on the integrated
candidate, independent clean-machine validation, and release publication have
not yet passed or been executed. The [v1.0 checklist](docs/release-readiness.md#v10-checklist)
tracks the remaining gates.
