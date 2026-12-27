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

The current implementation is Windows-specific and uses sequential ICMP scanning. Devices that block ICMP requests may not be discovered. Network adapter selection currently uses a simplified heuristic.

## Purpose

This project emphasizes hands-on implementation and understanding of networking fundamentals rather than relying entirely on existing networking libraries.

Intended for educational purposes and authorized network monitoring only.

## Project Status

Early development — v0.1.0