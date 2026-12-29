
# Network Monitor — Engineering Instructions

## Project Purpose

Build a professional network monitoring, observability,
and security anomaly detection platform.

This is an independent engineering portfolio project
focused on cybersecurity engineering, networking,
backend development, automation, and DevSecOps.

It is separate from Sentinel AI and the Sentinel
enterprise security lab.

Prioritize engineering quality, reliability, maintainability,
and demonstrable technical depth over feature quantity.

## Developer Preferences

- Implement requested changes directly in the workspace.
- Explain architectural decisions and engineering tradeoffs.
- Focus on why a solution was chosen rather than explaining
  every line of code.
- Inspect existing implementations before making changes.
- Treat the live repository as the source of truth.
- Preserve working functionality and backward compatibility.
- Avoid unnecessary rewrites and dependencies.
- Work through one engineering milestone at a time.
- Report limitations, assumptions, and incomplete verification.
- Never exaggerate project capabilities or performance.
- Do not commit or push without explicit approval.

## Development Environment

- Windows with PowerShell
- Python 3.12
- Node.js and npm
- VS Code
- Git and GitHub
- Scapy and Npcap for packet capture
- Use npm.cmd instead of npm when PowerShell blocks npm.ps1.
- Do not weaken Windows security policies.

Repository:
https://github.com/davianc17/network-monitor

## Architecture

### Backend

Python modules under src/:

- main.py: CLI entry point
- config.py: centralized application configuration
- network_config.py: network adapter discovery
- network.py: subnet calculations
- scanner.py: concurrent ICMP scanning
- discovery.py: ARP and device discovery
- enrichment.py: hostname and manufacturer enrichment
- assets.py: persistent asset registry
- database.py: active telemetry persistence
- capture.py: passive packet capture
- traffic_database.py: passive telemetry persistence
- detection.py: active anomaly detection
- traffic_detection.py: passive statistical detection
- alerts.py: persistent alert lifecycle
- service.py: concurrent monitoring orchestration
- repository.py: database query layer
- api.py: FastAPI REST API

### Frontend

React, TypeScript, Vite, Tailwind CSS,
TanStack Query, Recharts, and React Flow.

Dashboard pages:
- Overview
- Devices
- Topology
- Traffic
- Events
- History

Maintain the existing light teal/slate infrastructure
observability design.

Use route-based lazy loading and avoid unnecessary
frontend dependencies.

### Persistence

SQLite with WAL support, foreign keys, and busy timeouts.

Preserve historical telemetry, asset labels, alert IDs,
acknowledgments, and resolution history.

Never delete or reset the live database for testing.
Use temporary databases and synthetic fixtures.

## Current Progress

Status as of December 29, 2026.
Verify against the current repository before proceeding.

Implemented:
- IPv4 subnet discovery
- Concurrent ICMP scanning
- ARP-based device discovery
- MAC manufacturer and hostname enrichment
- Persistent asset registry
- Passive packet capture
- Directional traffic and flow statistics
- Historical telemetry storage
- Active and passive alert persistence
- Concurrent monitoring service
- FastAPI REST API
- React monitoring dashboard
- Interactive logical network topology
- Route-based frontend code splitting
- Centralized configuration foundation
- Active detection refinement
- Passive statistical detection refinement
- Monitoring-generated traffic attribution in service mode,
  with adjusted detection for comparison only
- Optional external TOML configuration with validated settings,
  centralized defaults, and explicit CLI overrides

Latest live verification:
- An active scan completed successfully.
- Active alert evidence displayed without formatting errors.
- A passive capture completed successfully.
- Historical passive alerts were preserved.
- No open passive alerts after the latest capture.

Attribution verification on December 29, 2026:
- A non-elevated Windows check against one on-link gateway
  matched the tagged IPv4 echo request and reply and left
  both ordinary ping packets unmatched.
- A second live check exercised the service probe, capture
  accounting, temporary SQLite persistence, and comparison.
  Adjusted packet rate decreased and the mixed flow count
  stayed the same.
- All 12 automated attribution tests passed. They covered
  matching, expiry, concurrent capacity, Windows API
  behavior, service fallback, legacy capture compatibility,
  baseline selection, and atomic persistence.
- The CLI help command ran, all 22 backend modules parsed,
  and git diff --check passed. The live database was untouched.

Full live comparison on December 29, 2026:
- Non-elevated service run on the authorized local /24 used
  the default 60-second scan interval and 30-second captures.
  It completed 7 scans and 12 captures in 368.7 seconds.
- All 12 captures had attribution and raw evaluation. The
  last two were evaluated against 10 and 11 preceding
  adjusted samples. Neither basis exceeded a passive
  threshold in those two captures.
- Tagged probe traffic was attributed. Flow rate showed the
  largest relative change, roughly 11%. Bandwidth, outbound
  throughput, and packet rate changed by less than 1%.
- No worker errors or attribution fallback occurred. Both
  workers exited through the normal service stop path.
  The temporary SQLite database used WAL, passed integrity
  and foreign-key checks. The live database was untouched.

The live checks were smoke tests. Attribution changes were
verified in the working tree and were not committed or pushed.

External configuration verification on December 29, 2026:
- All 15 automated tests passed, including default and partial
  TOML loading, rejection of invalid settings, precedence of
  explicit CLI flags, launcher and API settings, mocked
  Windows ping timeout, and temporary SQLite timeout.
- CLI help displayed the hostname-resolution flags, all 23
  backend and launcher modules parsed, and git diff --check
  passed. The full live baseline run preceded the external
  configuration changes.

## External Configuration

- Set NETWORK_MONITOR_CONFIG to the path of an optional TOML
  file. The process uses built-in defaults for omitted
  settings. An explicitly supplied file is checked at startup.
- Explicit CLI overrides take precedence over TOML for scan
  interval, worker count, capture duration, and supported
  hostname-resolution options.
- The development launcher applies the configured loopback
  API address and port. Direct Uvicorn launches use Uvicorn's
  own bind options. The configured API address and CORS
  origins are limited to loopback.

## Traffic Attribution

- Service mode uses Windows IP Helper with an in-memory
  bounded probe registry. The matcher checks the echo token,
  adapter, endpoints, direction, and expiry.
- Every captured packet contributes to raw telemetry. The
  companion SQLite record stores aggregate matched totals.
  A missing record means attribution was unavailable.
- Adjusted metrics subtract matched IPv4 echo traffic and
  retain any flow with unmatched packets. Adjusted baselines
  use preceding captures with the same local IP, adapter,
  attribution method, and comparable duration.
- Adjusted evaluations are logged for comparison only.
  Raw metrics drive passive alerts. A tagged backend failure
  returns service mode to ordinary ping and raw metrics for
  the rest of the run. The standalone scanner is unchanged.

## Detection Architecture

Active detection:
- New device detection
- MAC address change detection
- High latency detection
- Host and gateway unresponsiveness
- Consecutive observation confirmation and recovery
- Network-scoped alert subjects

Passive detection:
- Bandwidth spikes
- Packet-rate spikes
- Outbound traffic spikes
- Flow-count spikes

Passive thresholds use the maximum of:
- Configured minimum threshold
- Historical median multiplied by a configured factor
- Median plus scaled median absolute deviation

Current passive configuration:
- Minimum baseline: 10 captures
- Maximum baseline: 30 captures
- Median multiplier: 3
- MAD multiplier: 6
- Confirmation: 2 abnormal captures
- Recovery: 3 normal captures

Historical captures must use preceding baselines.
Never include a measurement in its own baseline.

Reconstruct detection history from SQLite where practical.
Avoid duplicate alert occurrences when reevaluating
the same telemetry.

## Engineering Roadmap

1. Monitoring-generated traffic attribution
   - Implementation and minimum live baseline verification are complete.
   - Adjusted metrics remain comparison-only. Any alert cutover requires
     separate approval and evidence from longer, more varied observation.

2. External configuration
   - Centralized defaults and optional TOML loading are implemented.
   - Verified default behavior, input validation, and settings precedence.

3. Automated testing
   - Subnet calculations and input validation.
   - Network adapter parsing.
   - Scanner behavior using mocked subprocesses.
   - Asset persistence.
   - Alert lifecycle and idempotency.
   - Statistical threshold calculations.
   - Confirmation and recovery sequences.
   - Database compatibility and migrations.
   - API endpoint behavior.
   - Use synthetic traffic and temporary databases.

4. GitHub Actions CI/CD
   - Backend tests and linting.
   - Frontend type checking and production builds.
   - Dependency and security checks where appropriate.
   - Reproducible development environments.

5. Deployment architecture
   - Separate host-level packet collection from the API
     and dashboard where appropriate.
   - Account for Windows Npcap limitations.
   - Evaluate Docker for compatible components.
   - Do not assume a container can observe host traffic.

6. Documentation and v1.0 release
   - Architecture diagrams.
   - Installation and usage instructions.
   - Detection methodology.
   - Measured performance results.
   - Security and visibility limitations.
   - Sanitized demonstration screenshots.

Do not begin subsequent milestones automatically.

## Known Limitations

- Switched Ethernet capture is adapter-visible, not
  comprehensive network-wide surveillance.
- ICMP failure does not prove a device is offline.
- ARP entries may be stale.
- MAC addresses can be randomized.
- Topology represents logical associations, not verified
  physical network connections.
- Statistical anomalies do not prove malicious activity.
- Raw passive measurements include active scan traffic.
  Adjusted metrics still include captured ARP, DNS, ICMP
  errors, and echoes with no matching live probe record.
- Live attribution was verified on one adapter and local
  subnet over a roughly six-minute run. The minimum adjusted
  baseline was reached. Longer runs, other adapters and
  networks, and live anomaly or recovery behavior remain
  unverified.
- Configuration changes require restarting the affected
  processes. A combined live launcher run with custom TOML
  settings has not been exercised.
- Sustained anomalies can influence historical baselines.
- Detection sequences do not yet enforce maximum time gaps.
- Network scope currently depends on local IP.
- Automated detection lifecycle tests remain outstanding.
- The API is intended for local access and lacks authentication.

## Security and Privacy

- Monitor only networks the user owns or is authorized to test.
- Keep the API bound to localhost unless explicitly approved.
- Do not expose credentials or private network telemetry.
- Do not collect or persist packet payloads unnecessarily.
- Never commit live databases, packet captures, private logs,
  secrets, environment files, or generated dependencies.
- Do not disable security controls to resolve development errors.

## Verification Commands

Backend syntax:
    python -m compileall -q src

CLI:
    python src/main.py --help

Active discovery:
    python src/main.py

Continuous monitoring:
    python src/main.py --service

Passive capture:
    python src/main.py --capture --duration 30

Alerts:
    python src/main.py --alerts --open-only

API:
    python -m uvicorn api:app --app-dir src --host 127.0.0.1 --port 8000

Frontend development:
    cd frontend
    npm.cmd run dev

Frontend production build:
    cd frontend
    npm.cmd run build

Use live network commands only with user authorization.

## Workflow

For substantial changes:
1. Inspect relevant files and Git status.
2. Explain the proposed architecture and tradeoffs.
3. Identify compatibility and security concerns.
4. Obtain approval for substantial architectural changes.
5. Implement the approved changes.
6. Run appropriate validation.
7. Review the resulting Git diff.
8. Summarize changes, test results, and remaining limitations.
9. Update this file after each engineering milestone. Record
   implementation progress, verification actually performed,
   known limitations, and remaining roadmap items. Preserve
   the existing architecture and development preferences.
10. Recommend a descriptive commit message.

Never claim that a test passed unless it was actually run.
Never overwrite unrelated uncommitted work.
