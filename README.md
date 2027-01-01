
# Network Monitor

![Version](https://img.shields.io/badge/version-1.0.0-blue)
![Platform](https://img.shields.io/badge/platform-Windows-blue)
![Tests](https://img.shields.io/badge/tests-117%20passing-brightgreen)
![Coverage](https://img.shields.io/badge/backend%20coverage-88%25-brightgreen)

A full-stack Windows network monitoring platform combining active device discovery, passive packet capture, traffic analysis, anomaly detection, historical observations, and interactive network visualization.

This project explores networking fundamentals, concurrent software architecture, network security engineering, database persistence, and performance optimization.

## Release Status

**Current version:** v1.0.0  
**Released:** December 31, 2026

[View Release](https://github.com/davianc17/network-monitor/releases/tag/v1.0.0) | [CI Results](https://github.com/davianc17/network-monitor/actions/runs/53046311692)

## Key Features

### Network Discovery

- Automatic network adapter discovery
- IPv4 subnet calculations
- Concurrent ICMP-based host discovery
- ARP-based device enrichment
- Persistent network asset identities
- Historical device observations
- Device labeling and tracking

### Passive Network Monitoring

- Packet capture using Scapy and Npcap
- Protocol classification
- Traffic-flow aggregation
- Bandwidth and packet-rate analysis
- Latency analysis
- Monitoring-generated ICMP traffic attribution
- Raw and attribution-adjusted telemetry comparisons

### Anomaly Detection

- Active device and reachability-change detection
- Statistical passive traffic anomaly detection
- Historical baselines
- Median absolute deviation
- Alert confirmation and recovery
- Persistent alert lifecycle management

### Dashboard

- Six interactive frontend views
- Network device inventory
- Interactive topology visualization
- Traffic and protocol analytics
- Alert management
- Historical network observations
- Service health and data freshness indicators

### Software Engineering

- FastAPI backend with 19 documented API paths
- Concurrent active and passive monitoring workers
- Transactional SQLite persistence
- Backup and restoration verification
- Automated regression testing
- GitHub Actions continuous integration

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, FastAPI |
| Frontend | React, TypeScript, Vite |
| Database | SQLite |
| Packet Capture | Scapy, Npcap |
| Active Discovery | Native Windows ICMP APIs |
| Visualization | Recharts, React Flow |
| Frontend Data Management | TanStack Query |
| Styling | Tailwind CSS |
| Testing | Python unittest, Vitest |
| CI | GitHub Actions |

## Architecture

```mermaid
flowchart TD
    A[Windows Network Adapter] --> B[Active Discovery Worker]
    A --> C[Passive Capture Worker]
    B --> D[Device Discovery and Enrichment]
    C --> E[Protocol and Flow Analysis]
    D --> F[(SQLite)]
    E --> F
    F --> G[Anomaly Detection]
    G --> F
    F --> H[FastAPI REST API]
    H --> I[React Dashboard]
```

Active and passive monitoring run concurrently. Observations are persisted in SQLite, evaluated by detection rules, and presented through a local dashboard.

Passive detection uses raw telemetry, while attribution-adjusted metrics are available for comparison.

## Verified Engineering Results

| Metric | Result |
|---|---:|
| Backend automated tests | 103 |
| Frontend automated tests | 14 |
| Total automated tests | 117 |
| Combined backend statement and branch coverage | 88.04% |
| Hosted CI jobs | 2/2 passed |
| Documented API paths | 19 |
| Frontend views | 6 |

Additional verification included:

- Successful database backup and restoration
- Database integrity and foreign-key checks
- Monitoring accounting invariant validation
- Frontend linting and TypeScript checks
- Reproducible frontend builds
- Zero known dependency vulnerabilities reported at release verification time

## Live Network Acceptance

Controlled live acceptance was performed on one authorized physical Windows Ethernet adapter connected to a /24 network.

| Metric | Result |
|---|---:|
| Monitoring duration | Approximately 371 seconds |
| Active network scans | 7 |
| Ping observations | 1,778 |
| Device observations | 152 |
| Persistent network assets | 22 |
| Passive traffic captures | 12 |
| Protocol observation records | 87 |
| Traffic-flow records | 1,711 |
| Attributed monitoring-generated packets | 210 |
| Reported worker errors | 0 |
| Attribution fallbacks | 0 |
| Database integrity violations | 0 |
| Accounting invariant violations | 0 |
| Reported graceful shutdown | Approximately 0.77 seconds |

Device observations include repeated observations of the same assets. The 152 device observations do not represent 152 unique devices.

## Performance Benchmarks

### Controlled Synthetic Workloads

| Operation | Before | After | Reduction |
|---|---:|---:|---:|
| Active-scan anomaly evaluation | 115.252 ms | 5.224 ms | 95.5% |
| Passive traffic anomaly evaluation | 8.811 ms | 3.625 ms | 58.9% |
| Attribution comparison | 1.993 ms | 1.505 ms | 24.5% |

### Additional Independent Audit Benchmarks

| Operation | Before | After | Reduction |
|---|---:|---:|---:|
| Passive evaluation | 2.495 ms | 1.461 ms | 41.4% |
| Raw packet accounting | 100.867 ms | 31.545 ms | 68.7% |

These benchmark sets represent different controlled workloads. Reductions measure individual operations, not complete network scan duration or production performance.

## Project Structure

```text
network-monitor/
├── src/                 # Monitoring service and backend
├── frontend/            # React and TypeScript dashboard
├── tests/               # Backend automated tests
├── benchmarks/          # Performance benchmarks
├── scripts/             # Verification and supporting scripts
├── docs/                # Engineering documentation
├── .github/workflows/   # Continuous integration
├── run.py               # Application launcher
├── requirements.txt
├── requirements-dev.txt
└── requirements-ci.txt
```

## Getting Started

### Prerequisites

- Windows x64
- Python 3.12
- Node.js and npm
- Git
- [Npcap](https://npcap.com/) for live packet capture
- Authorization to monitor the selected network

The verified development toolchain used Python 3.12.10 and Node.js 26.15.1.

### Clone the Repository

```powershell
git clone https://github.com/davianc17/network-monitor.git
cd network-monitor
```

### Install Dependencies

From the repository root:

```powershell
py -3.12 -m venv .venv/release-local

$python = ".venv/release-local/Scripts/python.exe"

& $python -m pip install --require-hashes -r requirements-ci.txt
& $python -m pip check

Push-Location frontend
npm.cmd ci
Pop-Location
```

### Launch the Application

```powershell
& $python run.py
```

The launcher starts the monitoring service, local API, and dashboard.

Keep the unauthenticated API bound to loopback.

### Configuration

Optional configuration can be supplied using a TOML file.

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

Set the configuration path before launching:

```powershell
$env:NETWORK_MONITOR_CONFIG = (Resolve-Path .\network-monitor.toml).Path

& $python run.py
```

See the deployment documentation for adapter selection, configuration overrides, and troubleshooting.

## Automated Testing

### Backend

```powershell
python -m pip install -r requirements-dev.txt

$env:PYTHONPATH = "src"

python -m coverage run -m unittest discover -s tests -v

python -m coverage report
```

### Frontend

```powershell
cd frontend

npm.cmd ci
npm.cmd run lint
npm.cmd test
npm.cmd run build
```

Offline tests use synthetic packets, mocked network commands, and disposable SQLite databases. They do not require live network capture.

## Continuous Integration

GitHub Actions provides automated backend and frontend verification, including:

- Regression testing
- Coverage measurement
- Static analysis
- Type checking
- Frontend builds
- Dependency audits
- Offline smoke testing

[View Hosted CI](https://github.com/davianc17/network-monitor/actions/runs/53046311692)

## Documentation

- [Engineering Benchmarks and Verification](docs/benchmarks.md)
- [Native Windows Deployment Guide](docs/deployment.md)
- [Release Readiness](docs/release-readiness.md)
- [Changelog](CHANGELOG.md)

## Security and Limitations

- This application is intended for educational use and authorized network monitoring.
- Active discovery depends on Windows networking APIs.
- Live packet capture depends on Npcap and access to the selected adapter.
- Live acceptance covered one Windows development host, one physical adapter, and one /24 network.
- Independent clean-machine deployment and broader hardware compatibility remain unverified.
- Devices that block ICMP requests may go undiscovered.
- Passive monitoring is limited to traffic visible to the selected adapter.
- Passive anomaly spike and recovery behavior was validated synthetically.
- The local API is unauthenticated and must remain bound to loopback.
- The project is not a production intrusion detection system or an enterprise-wide network visibility solution.

## Engineering Workflow

This project was developed through an AI-assisted engineering workflow involving requirements definition, architecture planning, implementation, coordinated development worktrees, independent agent audits, regression testing, and live acceptance.

Engineering priorities included maintaining API contracts, improving transaction boundaries, preventing regressions, documenting performance measurements, and preserving network accounting integrity.

## Project Status

The v1.0.0 engineering milestone is complete.

Future development will be driven by significant defects, learning objectives, or justified technical requirements.

## Author

**Davian Cabral**

Computer Science Honors Student | University of Rhode Island  
Cook-Cohen Scholar

[GitHub](https://github.com/davianc17) | [LinkedIn](https://www.linkedin.com/in/davian-cabral/)
