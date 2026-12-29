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

No external Python dependencies are currently required.

## Initial Results

Successfully scanned a local /24 network containing 254 usable IPv4 addresses and identified 10 ICMP-responsive hosts.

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
