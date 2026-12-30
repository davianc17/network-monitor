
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
- Automated backend suite with shared synthetic fixtures,
  temporary SQLite databases, and statement and branch reports
- GitHub Actions verification workflow with pinned Windows
  toolchains, locked dependencies, and dependency audits
- Idempotent recording of resolved device-change events
- Release-readiness safeguards: bounded service shutdown, fatal exit
  propagation, independent readiness and freshness, an isolated offline
  smoke runner, and a read-only retention preview
- Persisted effective collection cadence with backward-compatible freshness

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

Automated testing verification on December 29, 2026:
- Backend suite ran 52 tests. All 15 existing tests still
  passed. Overall, 51 tests passed and one recorded a known
  expected failure. There were no unexpected failures.
- Coverage across src was 77.5% of statements and 62.8% of
  branches, or 74.1% combined. The report measures the main
  test process; the separate TOML/CLI subprocess test passed.
- The suite covered IPv4 subnet and adapter parsing,
  concurrent ping, asset upserts, active and passive alert
  lifecycles, threshold math, alert replay, attribution and
  fallback, SQLite migration and rollback, TOML and CLI
  precedence, and in-process FastAPI requests.
- The frontend production build passed. Vite emitted a
  non-blocking React Compiler Runtime directive warning.
  Starlette emitted an HTTPX TestClient deprecation warning.
- Verification used synthetic data and temporary databases.
  No production code changes were needed for this milestone.

CI verification on December 29, 2026:
- A clean Python 3.12.10 virtual environment installed 52 hash-locked
  packages. Declared requirements, pip check, and Ruff checks passed.
- The locked backend ran 54 cases with 53 passes and the existing
  expected device-change replay failure. The two added cases cover
  failed SQLite migration rollback and invalid TOML at CLI startup.
  Combined coverage remained 74.1%.
- Two independent frontend installs and builds with Node.js 26.15.1
  and npm 11.21.3 produced 19 files each with identical relative paths
  and SHA-256 digests. Frontend lint emitted six warnings per run.
- Both dependency audits reported zero known advisories for the tested
  versions at verification time.
- Workflow YAML and event, permission, runner, and action pin checks
  passed locally. GitHub-hosted execution remains pending.

Session closeout on December 29, 2026:
- Gemini CLI has a root instruction file that imports this
  file. Import targets and handoff links were checked locally.
- Testing, benchmark documentation, CI, and handoff changes are
  uncommitted. The hosted CI run awaits approval to publish the workflow.
  See [docs/handoff.md](docs/handoff.md) for the exact working-tree status
  and next steps.
- All session-started monitoring, build, and test operations had exited.
  The closeout review collected no new benchmark measurements.

Device-change replay follow-up:
- On the working tree over `e1e1d4d`, `NEW_DEVICE` and `MAC_CHANGED`
  are written directly as resolved events once per scan, rule, and
  subject. The write leaves existing rows and their acknowledgments
  intact. The alert schema and passive alert path are unchanged.
- All 55 backend tests passed. The previous expected failure now
  passes, and eight concurrent evaluations of one synthetic scan
  produced exactly two expected events. A later scan still recorded
  a new MAC change. Ruff and git diff --check passed.

Release-readiness verification on December 29, 2026:
- [Hosted CI for e1e1d4d](https://github.com/davianc17/network-monitor/actions/runs/52625092559)
  passed both Windows jobs. Candidate CI configuration was checked locally
  and has not run on a hosted runner.
- A clean hash-locked Python install and a separate npm ci install passed.
  All 68 backend tests passed. Backend coverage was 78.9% of statements,
  65.4% of branches, and 75.8% combined. Ruff, dependency consistency,
  frontend lint, TypeScript and the production build passed. Both
  dependency audits returned zero known findings at verification time.
- Two isolated offline smoke runs passed, including anomaly confirmation
  and recovery, acknowledgment, replay, raw and adjusted attribution
  accounting, graceful synthetic shutdown, and database checks.
- The retention projection preserved current detector results in the
  synthetic fixture. No live testing or historical deletion occurred.
  See [the release checklist](docs/release-readiness.md) for remaining gates.

Release follow-up:
- Synthetic SQLite backup and restore passed. All nine application tables
  matched, including a committed WAL asset label, acknowledged and resolved
  alert history, and attribution. No production database was opened.
- Live smoke scope and prerequisites are documented. Collector-only CLI
  cadence persistence is verified offline. An additive migration preserves
  existing rows and API payloads. Rows without cadence use API configuration.
- Final offline checks passed with 73 backend tests and 78.0% combined
  coverage. The offline smoke, restore rehearsal, dependency consistency,
  Ruff, frontend lint, TypeScript, and production build passed. A real
  Windows Ctrl+Break check with a synthetic child verified launcher cleanup.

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
   - Backend regression suite and coverage reporting are implemented.
   - Resolved device-change alert replay is covered and fixed.
     Expand discovery, enrichment, and capture protocol coverage
     as those areas change.

4. GitHub Actions CI/CD
   - Verification workflow implemented and exercised locally:
     backend tests, coverage and lint, frontend lint and build,
     dependency audits, and locked Windows toolchains.
   - Hosted verification passed for `e1e1d4d`. Verify the release candidate
     after approved publication. Deployment is a separate milestone.

5. Deployment architecture
   - Separate host-level packet collection from the API
     and dashboard where appropriate.
   - Account for Windows Npcap limitations.
   - Evaluate Docker for compatible components.
   - Do not assume a container can observe host traffic.

6. Documentation and v1.0 release
   - Candidate offline verification and the release runbook are complete.
   - Hosted candidate checks, authorized live validation on fresh Windows
     with Npcap, packaging, and release notes remain. The synthetic
     restore rehearsal passed.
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
- The Python CI lock targets Windows x64 and CPython 3.12. Candidate hosted
  execution and cross-platform equivalence remain unverified.
- Retention is unlimited. The preview is read-only. It protects
  references and current detector dependencies, with no guarantee for
  arbitrary archived replays, novel capture durations, or settings changes.
- Npcap idle capture and native calls can delay shutdown. The service has
  a bounded join and the launcher has a forced-stop fallback. Freshness
  is inferred from timestamps and recorded cadence, with configuration
  fallback for older observations and one-off scans.
- Sustained anomalies can influence historical baselines.
- Detection sequences do not yet enforce maximum time gaps.
- Network scope currently depends on local IP.
- Existing duplicate device-change rows from older revisions are
  retained. The updated writer prevents new duplicates on replay.
- Localized or multiline ipconfig output, full malformed-IP
  validation, and more capture protocol and device enrichment
  paths are outside the current automated coverage.
- The API is intended for local access and lacks authentication.

## Engineering Benchmarks and Metrics

- Maintain docs/benchmarks.md as the append-only history of
  verified performance, scalability, reliability, security,
  automated testing, and optimization measurements. Update it
  after every relevant engineering milestone.
- For each measurement record the date and Git revision or
  working-tree state, component, environment, dataset size,
  method, reproduction commands, sample size, run count, and
  limitations or sources of error. Report baseline and changed
  values with absolute and percentage deltas where comparable.
  State when no comparable baseline exists.
- Use repeatable benchmark scripts where appropriate. Prefer
  repeated runs, include spread, and keep synthetic workloads,
  live measurements, and historical reports clearly labeled.
  Preserve previous results and explain any method changes
  before comparing results across milestones.
- Keep a concise summary of the strongest verified evidence
  in README.md and maintain potential resume accomplishments
  in docs/benchmarks.md. Quantify only what the evidence
  supports. Never publish private telemetry, secrets, packet
  captures, or private logs. Record the limits of each security
  check without generalizing it into a security guarantee.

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

Keep this file canonical across coding agents. Gemini CLI imports it
through the root project instruction file. Read
[docs/handoff.md](docs/handoff.md) before resuming work in a new session.
Refresh the handoff after each milestone and before switching coding
agents. Record the current Git state, verified results, and the next
action with any approvals or dependencies. Keep quantitative history
in [docs/benchmarks.md](docs/benchmarks.md).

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
   For milestones with quantitative verification, also update
   docs/benchmarks.md and refresh the README summary where useful.
   Refresh docs/handoff.md with the current worktree state.
10. Recommend a descriptive commit message.

Never claim that a test passed unless it was actually run.
Never overwrite unrelated uncommitted work.
