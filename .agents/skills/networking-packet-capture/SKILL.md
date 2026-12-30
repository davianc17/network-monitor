---
name: networking-packet-capture
description: >-
  Guides work on IPv4 subnetting, Windows adapter discovery, concurrent ICMP
  scanning, ARP parsing, MAC/hostname enrichment, Scapy/Npcap capture, and
  Windows IP Helper echo attribution. Use when inspecting or modifying
  networking or packet capture code.
---

# Networking and Packet Capture

## Key Modules

- `src/network.py`: Bitwise IPv4 network, broadcast, and usable host generation.
- `src/network_config.py`: `ipconfig` parsing and active adapter selection.
- `src/scanner.py`: Concurrent `ping` subprocess probing with stop-event checks.
- `src/discovery.py`: Dynamic `arp -a` table parsing and host merging.
- `src/enrichment.py`: Local MAC lookup, LAA bit (`0x02`) check, `manuf` OUI
  lookup, and optional reverse DNS.
- `src/capture.py`: Scapy `sniff(..., store=False)`, protocol classification,
  directional byte accounting, and 5-tuple flow aggregation.
- `src/windows_probe.py`: `ctypes` bindings for `iphlpapi.dll` `IcmpSendEcho2Ex`.
- `src/probe_attribution.py`: Token-based matching of tagged IPv4 echo packets.

## Safety Rules

- Never execute live scans or packet captures without explicit user authorization
  for the exact adapter and CIDR.
- Do not store packet payloads; store only aggregate counters and flow metadata.
- Keep `windows_probe.py` pointer/buffer lifetimes scoped to the native call and
  close handles in `finally`.
- Preserve ordinary ping fallback when tagged probes fail in `service.py`.
- Test capture and attribution logic offline using synthetic Scapy frames.

## Verification

```powershell
$env:PYTHONPATH = "src"
.venv\ci-backend\Scripts\python.exe -B -m unittest tests.test_network tests.test_scanner tests.test_probe_attribution tests.test_traffic_attribution -v
```
