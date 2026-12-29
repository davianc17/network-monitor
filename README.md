# Network Monitor

A Python-based network discovery and security monitoring project built from the ground up to explore networking fundamentals, device discovery, and network security engineering.

## Current Features

- Automatic Windows network configuration detection
- Network adapter parsing and selection
- Manual IPv4 subnet and broadcast calculations
- Bitwise IP address conversion
- Dynamic host address generation
- ICMP-based device discovery
- Sequential network scanning

## Project Structure

```text
network-monitor/
├── src/
│   ├── main.py
│   ├── network.py
│   ├── network_config.py
│   └── scanner.py
├── tests/
├── .gitignore
└── README.md
```

## Technologies

- Python 3
- Windows networking utilities
- IPv4 and ICMP
- Python subprocess module
- Git and GitHub

## Getting Started

Requires Python 3 and Windows.

```bash
git clone https://github.com/davianc17/network-monitor.git
cd network-monitor
python src/main.py
```

Install the backend dependencies with `python -m pip install -r requirements.txt`
before running the monitor.

## Verified engineering results

- Ran seven scans and 12 captures in a six-minute live service check.
  Both workers shut down cleanly, and the isolated SQLite database passed
  integrity and foreign-key checks. Attribution reduced the mean flow rate
  by about 11% in that run. Raw metrics continued to drive alerts.
- Ran 54 backend regression cases with 53 passes and one tracked expected
  failure. Backend coverage reached 77.5% of statements and 62.8% of branch
  outcomes. The frontend production build passed.
- Reproduced all 19 frontend build files byte-for-byte across two clean
  local installs from the same lockfile and Windows toolchain.
- Measured a 36.7 ms median cost (+31.5%) for attribution in an offline replay
  of 5,760 synthetic frames, over seven runs per mode. Raw counters agreed
  in every run.

Methods, historical results, limitations, and portfolio or resume candidates
are maintained in [Engineering benchmarks and verification](docs/benchmarks.md).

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

CI runs focused Python lint, backend tests with coverage, frontend lint and
type checking, a production build, and dependency audits. The backend audit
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
& $ciPython -m ruff check --select E9,F63,F7,F82 src tests benchmarks run.py
& $ciPython -B -m coverage run -m unittest discover -s tests -v
& $ciPython -B -m coverage report
& $ciPython -m pip_audit --require-hashes --disable-pip -r requirements-ci.txt
```

For the frontend job, use `npm.cmd ci --no-audit`, `npm.cmd run lint -- src`,
`npm.cmd run build`, and `npm.cmd audit --audit-level=high` from `frontend`.

## Development Roadmap

- [x] IPv4 subnet calculations
- [x] Automatic network configuration detection
- [x] Sequential ICMP scanning
- [ ] Concurrent network scanning
- [ ] MAC address and hostname discovery
- [ ] Latency measurement
- [ ] Continuous device monitoring
- [ ] Packet capture and protocol analysis
- [ ] Rule-based security detection
- [ ] SQLite data persistence
- [ ] API and monitoring dashboard
- [ ] Automated testing
- [ ] Docker and CI/CD integration

## Current Limitations

Windows is required for active scanning. Devices that block ICMP requests
may go undiscovered, and adapter selection uses a simplified heuristic.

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

## Project Status

Early development — v0.1.0
