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
