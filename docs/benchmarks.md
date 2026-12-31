# Engineering benchmarks and verification

This record contains shareable engineering measurements. Historical reports,
reproduced runs, and synthetic benchmarks are labeled separately. Keep prior
results when adding a comparable run. Record the revision, commands, environment,
workload, sample sizes, absolute and percentage changes, and measurement limits.
Keep private capture data, addresses, credentials, and logs out of this record.

## 2026-12-29 — Synthetic packet accounting and attribution

**Status:** Repeated offline benchmark. Production code at `223816e`.
The benchmark script and testing changes were in the working tree.

**Environment and workload:** Windows 11 AMD64, Python 3.12.10, Scapy 2.8.0.
One Python process replayed 192 distinct decoded Ethernet frames covering 32
synthetic peers. Each timed run processed 5,760 frames, including 1,920 tagged
echo requests or replies. The mix also included ordinary ICMP, TCP, UDP, and ARP.

**Method:** Run the same workload through raw packet accounting and through raw
accounting with registry matching enabled. One warm-up and seven measured runs
per mode. Mode order alternated. The script verifies each synthetic label,
the total matched packet count, and that all raw counters agree between modes.

From the repository root with the Python dependencies installed:

```powershell
$env:PYTHONPATH = "src"
python -B benchmarks/packet_accounting.py --rounds 30 --repeats 7
```

| Metric | Raw accounting | With attribution | Change |
| --- | ---: | ---: | ---: |
| Median elapsed time | 116.499 ms | 153.216 ms | +36.718 ms (+31.5%) |
| Median throughput | 49,442.6 frames/s | 37,593.9 frames/s | −11,848.7 frames/s (−24.0%) |
| Observed elapsed range | 113.184–122.291 ms | 143.564–159.638 ms | — |

Measured elapsed times in milliseconds, in run order:
raw 116.499, 113.184, 114.423, 120.361, 115.748, 120.971, 122.291.
Attributed 147.047, 156.397, 153.216, 159.638, 154.112, 148.232, 143.564.
Deltas were calculated before rounding. All correctness checks passed.

**Limits:** The timers exclude frame construction, packet decoding, Npcap,
probe generation, registry writes, SQLite, and concurrent capture. The workload
reuses decoded objects and freezes the registry clock. CPU scheduling, cache
effects, and the unusually high tagged share can affect the result. These
rates describe a replay workload and do not establish a live capture ceiling.

## 2026-12-29 — Live service stability and attribution

**Status:** Observed live verification, one full minimum-baseline run on the
working tree before attribution was committed as `fe50999`. Two earlier
single-target smoke checks exercised the Windows sender and capture path.

**Environment and workload:** Non-elevated Windows, Scapy/Npcap, one adapter on
an authorized IPv4 subnet, and an isolated SQLite database. Default cadence of
60 seconds between scan starts and 30 seconds per capture.

**Method:** The isolated harness started `MonitoringService` with the default
settings and stopped it through the normal stop path after two adjusted
evaluations. It compared raw rates and rates after removing positively matched
scanner echoes. Raw metrics continued to drive alerts. The isolated harness
was run interactively and was not retained. The standard service entry point
for equivalent cadence is shown below. Use it only with authorization and an
isolated test workspace and database.

```powershell
python src/main.py --service --interval 60 --duration 30
```

Collect at least 12 compatible captures, stop after two adjusted evaluations,
then check `PRAGMA integrity_check` and `PRAGMA foreign_key_check` against
the isolated database. Service logs provide the raw and adjusted comparison.

**Results:** Seven scans and 12 captures completed in 368.7 seconds. All 12
captures were evaluated on the raw basis, and the adjusted detector evaluated
the final two against 10 and 11 prior samples. Mean adjusted flow rate was
about 11% lower. Mean bandwidth, packet rate, and outbound throughput each
changed by less than 1%. The public record reports relative changes only.
Neither basis exceeded a passive threshold in those two evaluations. There
were zero worker errors, zero attribution fallbacks, zero foreign-key
violations, and no workers left running. SQLite reported `ok` in WAL mode.
The earlier control matched the tagged request and reply and left the two
ordinary ping packets unmatched.

**Limits:** One subnet, one adapter, and one roughly six-minute window.
Ordinary traffic was uncontrolled. The control verifies discrimination for
that probe pair and does not estimate recall for all probes. The run does not
establish an uptime rate, false-positive reduction, or live recovery behavior.
Traffic aggregates and packet details from the network are excluded here.

## 2026-12-29 — Backend regression suite and frontend build

**Status:** Reproduced on Windows with Python 3.12, an uncommitted testing
milestone over `223816e`, and unchanged production code. The preceding milestone
ran 15 passing tests. The expanded suite uses synthetic fixtures, mocked
network commands, in-process FastAPI requests, and temporary SQLite databases.

```powershell
python -m pip install -r requirements-dev.txt
$env:PYTHONPATH = "src"
python -B -m coverage run -m unittest discover -s tests -v
python -B -m coverage report
Push-Location frontend
npm.cmd run build
Pop-Location
```

**Results:** Final measured suite of 52 cases, 51 passes and one expected
failure, with no unexpected failures. The original 15 still passed.
The suite added 37 cases (+246.7%) and 36 passing cases (+240.0%). There is
no comparable earlier coverage measurement. The final report covered
1,214 of 1,567 statements (77.5%), 289 of 460 branch outcomes (62.8%), and
74.1% combined across `src/`. The frontend production build passed.

**Limits:** Counts measure breadth and do not establish defect rates.
Coverage measures execution in the main test process. The separate CLI
subprocess passed and is outside that measurement. The expected failure
documents duplicate resolved device-change alerts on scan replay.
Starlette emitted a TestClient deprecation warning and Vite emitted a
React Compiler Runtime bundling warning.

## 2026-12-27 — Initial IPv4 discovery

**Status:** Historical project report first recorded in README at `0aa4c35`.
It reported scanning a /24 with 254 usable addresses and identifying 10
ICMP-responsive hosts. This is the original report and has not been
independently reproduced against the same environment.

**Method and limits:** The README identified Windows ICMP discovery and
documented `python src/main.py`. It did not record timings, hardware,
repeat count, loss, or a comparable baseline. The host count is reachability
at the time of the scan, rather than a device inventory or throughput metric.

## 2026-12-29 — Locked CI verification and frontend reproducibility

**Status:** Reproduced locally. Uncommitted CI and test changes over
`223816e`. The [GitHub Actions workflow](../.github/workflows/ci.yml) has
not run on a hosted runner.

**Environment and method:** Windows 11 x64, Python 3.12.10, Node.js 26.15.1,
and npm 11.21.3. A clean Python virtual environment installed 52 packages
from the hash-locked Windows requirements. The final backend run checked
the declared requirements, dependency consistency, Ruff rules, tests and
coverage, and known advisories. See the [CI reproduction instructions](../README.md#continuous-integration).

For the frontend comparison, copy `src/`, `public/`, the package files,
Vite and TypeScript settings, lint configuration, and `index.html` into each
of two empty directories. In each, run the following and compare the ordered
relative paths and SHA-256 digests:

```powershell
npm.cmd ci --no-audit
npm.cmd run lint -- src
npm.cmd run build
npm.cmd audit --audit-level=high
Get-ChildItem dist -Recurse -File | ForEach-Object {
    [PSCustomObject]@{
        Path = Resolve-Path -LiteralPath $_.FullName -Relative
        SHA256 = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash
    }
} | Sort-Object Path
```

**Results:** 54 backend cases, up two from 52 (+3.8%), with 53 passes and
one existing expected failure. The new cases verified that a failed legacy
SQLite migration preserves the original schema and data, and that invalid
TOML stops CLI dispatch. Combined coverage held at 74.1%. Python lint and
dependency checks passed. Both clean frontend builds produced 19 files,
with zero path or digest differences. Frontend lint passed with six warnings
per run. Both dependency audits returned zero known findings for the versions
checked on that date.

**Limits:** One OS and toolchain combination and two frontend builds. The
Python lock pins distribution artifacts, including the source distribution
where a wheel is unavailable. It does not establish bit-for-bit backend
builds. Advisory results depend on registry data at query time. Existing
Starlette and Vite warnings remain. Workflow parsing and policy checks ran
locally, with hosted execution still pending.

## 2026-12-29 — Device-change replay regression

**Revision and environment:** Working tree over `e1e1d4d`, Windows x64,
Python 3.12.10, and hash-locked backend dependencies. One full suite run used
synthetic scans and temporary SQLite databases.

**Method:** Use the [CI backend commands](../README.md#continuous-integration).
The regression replays a saved device-change scan and checks that original
rows and acknowledgment survive. A second case evaluates one scan eight
times across up to four workers, then checks that a later scan can still
record a new MAC change.

**Results:** 55 of 55 cases passed, up from 53 passes and one expected
failure across 54 cases. The concurrent case produced two rows, one per
expected rule. Combined coverage increased from 74.1% to 74.3%
(+0.2 percentage points on the rounded reports).

**Limits:** The concurrency check is one synthetic workload. It does not
measure throughput, large-history performance, or live network behavior.
Historical duplicates were retained. The attribution benchmark was not rerun.

## 2026-12-29 — Release-readiness verification

**Revision and environment:** Uncommitted candidate over `e1e1d4d`,
Windows x64, Python 3.12.10, Node.js 26.15.1, and npm 11.21.3. The previously
published revision passed both hosted Windows jobs. [Hosted baseline run](https://github.com/davianc17/network-monitor/actions/runs/52625092559)

**Method:** Fresh isolated Python and frontend installs using the checked-in
locks. See the [CI reproduction commands](../README.md#continuous-integration)
and [offline smoke runbook](release-readiness.md#offline-release-smoke-test).
One final measured backend suite run, one clean frontend build, and two
offline smoke runs on separate new SQLite databases.

**Results:** All 68 backend tests passed, up 13 cases from the prior 55
(+23.6%). Coverage was 1,417 of 1,795 statements (78.9%), 357 of 546 branch
outcomes (65.4%), and 75.8% combined (+1.5 percentage points from 74.3%).
Both smoke runs observed two synthetic raw echo packets, one matched
packet, an unchanged mixed-flow count, and passing shutdown and SQLite
checks. The retention projection fixture used 10 scans and 40 captures.
The two projected detector comparisons agreed with the original fixture,
and alert acknowledgments and asset labels were retained. Frontend lint
passed with six existing warnings. TypeScript, production build, and both
package advisory checks passed. Advisory findings were zero at query time.

**Limits:** The candidate did not run on hosted CI or on a live network.
The smoke results do not measure Npcap shutdown or capture accuracy. The
projection does not establish equivalence for all archived histories or
future settings. Vite and Starlette warnings remain. Previous attribution
measurements were preserved and not rerun.

## 2026-12-29 — Synthetic SQLite backup and restore

**Revision and method:** Uncommitted release candidate over `e1e1d4d`, Windows
x64 and the locked Python 3.12.10 environment. One CLI rehearsal and one
focused regression run used new synthetic databases and SQLite's online
backup API with a committed WAL change. See the [rehearsal command](release-readiness.md#isolated-backup-and-restore-rehearsal).

**Results:** The source, backup, and restore matched across all nine
application tables and all 55 rows. The restored fixture included two alerts,
one acknowledged and resolved alert, one asset with its committed WAL label,
and one attribution record. SQLite integrity returned `ok` and the foreign
key check found zero violations. The regression also rejected directory reuse.

**Limits:** Synthetic data only. Neither production backup size and restore
time nor cross-version compatibility was measured. No attribution timing
measurement was repeated.

## 2026-12-29 — Effective cadence and launcher shutdown verification

**Method:** Uncommitted candidate over `e1e1d4d`, Windows x64 and the
existing locked Python environment. Ran one full regression suite, one
offline smoke and restore rehearsal, and one frontend lint, TypeScript and
build pass. See [release-readiness commands](release-readiness.md).
The smoke runner recorded synthetic overrides of 75 seconds for scans and
45 seconds for captures. A separate Windows console check sent Ctrl+Break
to a launcher running one short-lived synthetic child.

**Results:** 73 backend tests passed, up five from 68 (+7.4%). Coverage
was 1,463 of 1,806 statements (81.0%), 374 of 550 branches (68.0%), and
78.0% combined (+2.2 percentage points). Both synthetic rehearsals passed.
The standalone launcher check changed from Windows exit code
`0xC000013A` without cleanup to exit code 0 with cleanup logged. This is
a behavior check, not a shutdown latency comparison.

**Limits:** No live-network measurements in this entry. The synthetic
child does not verify Npcap or system DNS cancellation. Hosted CI results
for the uncommitted candidate are unavailable.

## 2026-12-30 — Detection query connection reuse and snapshot benchmark

**Status:** Repeatable offline benchmark. Working tree on local branch
`refactor/engineering-quality` over `101136f`.

**Environment and workload:** Windows 11, Python 3.12.10, SQLite 3.49.1.
Synthetic WAL-backed SQLite database with 64 hosts, 20 scans, and 40 captures
(including one MAC change on the final scan and matched attribution rows).

**Method:** One warm-up and seven measured runs calling `evaluate_scan()`,
`evaluate_traffic()`, and `compare_traffic_attribution()` on the same
fixture before and after connection reuse (`F-03`) and read-only snapshot
isolation (`F-04`).

```powershell
$env:PYTHONPATH = "src"
.venv\ci-backend\Scripts\python.exe -B benchmarks/detection_queries.py --hosts 64 --scans 20 --captures 40 --repeats 7
```

| Operation | Before median (range) | After median (range) | Change |
| --- | ---: | ---: | ---: |
| `evaluate_scan()` | 115.252 ms (109.647–137.409) | 5.224 ms (5.118–5.564) | −110.028 ms (−95.5%) |
| `evaluate_traffic()` | 8.811 ms (8.461–9.404) | 3.625 ms (3.460–3.654) | −5.186 ms (−58.9%) |
| `compare_traffic_attribution()` | 1.993 ms (1.901–2.764) | 1.505 ms (1.459–1.641) | −0.488 ms (−24.5%) |

SQLite `PRAGMA integrity_check` returned `ok`.

**Limits:** Single synthetic dataset on local SSD with no concurrent writer
contention. Gains reflect eliminated connect/close and per-statement commit
overhead rather than live network or multi-process throughput.

## 2026-12-31 — Backend audit verification and synthetic benchmarks

**Status:** Repeated offline benchmark and test-suite verification comparing
the engineering-quality refactor baseline (`17351f3`) with the backend audit
candidate (`audit/backend` at `f99c7d0`). These results are separate from the
earlier 2026-12-30 refactor benchmark above because the baseline for this
comparison already includes connection reuse (`F-03`) and read-only snapshots
(`F-04`).

**Environment and workload:** Windows 11 x64, CPython 3.12.10, SQLite 3.49.1,
Scapy 2.8.0. Detection fixture held 64 hosts, 20 scans, and 40 captures.
Packet accounting replayed 5,760 decoded frames per sample from 192 unique
synthetic frames, including 1,920 tagged frames per sample. One warm-up and
seven measured runs per operation or mode.

```powershell
$env:PYTHONPATH = 'src'
python -B benchmarks/detection_queries.py --hosts 64 --scans 20 --captures 40 --repeats 7
python -B benchmarks/packet_accounting.py --rounds 30 --repeats 7
```

| Operation | Baseline `17351f3` median (range) | Candidate `f99c7d0` median (range) | Median change |
| --- | ---: | ---: | ---: |
| Active evaluation | 4.023 ms (3.902–4.144) | 4.042 ms (3.994–4.361) | +0.019 ms (+0.5%) |
| Passive evaluation | 2.495 ms (2.390–2.812) | 1.461 ms (1.345–1.567) | −1.034 ms (−41.4%) |
| Attribution comparison | 1.119 ms (1.072–1.378) | 1.092 ms (1.081–1.224) | −0.027 ms (−2.4%) |
| Raw packet accounting | 100.867 ms (97.926–112.548) | 31.545 ms (30.987–32.446) | −69.322 ms (−68.7%) |
| Attributed packet accounting | 125.179 ms (124.337–132.567) | 54.073 ms (53.110–54.681) | −71.106 ms (−56.8%) |

Backend suite results: `17351f3` passed 97/97 tests (89.68% statements, 81.85%
branches, 87.836% combined); `f99c7d0` passed 103/103 tests (89.82%
statements, 82.31% branches, 88.032% combined). Both passed the native ICMP
open/close test outside the restricted sandbox without sending an echo.
SQLite integrity returned `ok` in both detection benchmarks.

**Limits:** Single-host, small synthetic workload results excluding live
capture, native probe latency, and concurrent database writer contention.
Overlapping active and comparison ranges do not establish a consistent
difference.

## 2026-12-31 — Controlled live Windows/Npcap acceptance (v1.0.0 candidate)

**Status:** Observed authorized live verification on `refactor/engineering-quality`
at `aa122db` (version reconciled to `1.0.0` over integration candidate `d2ea641`).

**Environment and workload:** Non-elevated Windows 11 x64, CPython 3.12.10,
Scapy 2.8.0, Npcap, one physical Ethernet adapter on an authorized home IPv4
`/24` subnet (254 usable host addresses), disposable SQLite database outside
the repository, shared TOML config (`scan_interval = 60`,
`duration_seconds = 30`, `resolve_names = false`). Private addresses, MACs,
hostnames, adapter GUIDs, and packet contents are excluded.

**Method:** Supervised `src/main.py --service --interval 60 --duration 30`
until 12 persisted captures and at least two full adjusted comparison
evaluations were recorded, then sent `CTRL_BREAK_EVENT` for graceful shutdown.
Read-only SQLite verification checked WAL mode, integrity, foreign keys,
direction sums, protocol packet sums, attribution bounds, and relative deltas.

**Results:**
- **Independently verified live database and log evidence:**
  - Completed **7 scans** (`1,778` ping observations, `152` device
    observations, `22` assets) and **12 captures** (`87` protocol rows,
    `1,711` flows, `12` `windows-icmp-echo-v1` attribution rows).
  - **10** warming-up comparison entries and **10** separate baseline
    messages (not 20 comparison entries), plus **2** full adjusted comparison
    evaluations (captures #11 and #12 against 10 and 11 prior samples).
  - Attribution matched `210` total packets (range `4–34` per capture).
    Mean relative **adjusted telemetry** differences (not reductions in actual
    network traffic): bandwidth **−0.453%**, outbound **−0.564%**, packet rate
    **−1.258%**, flow rate **−11.899%**.
  - Zero worker errors, zero attribution fallbacks, zero direction/protocol/
    attribution/flow accounting violations, zero foreign-key violations,
    `PRAGMA journal_mode = wal`, `PRAGMA integrity_check = ok`.
  - Observed active alerts (`2` open `HIGH_LATENCY`, `1` open
    `HOST_UNRESPONSIVE`, `1` resolved `NEW_DEVICE`). No passive anomalies
    occurred under ordinary traffic; raw metrics remained authoritative.
  - Both workers stopped cleanly via `CTRL_BREAK_EVENT` with exit code **0**.
- **Reported historical run observations (not independently re-measured):**
  - Total elapsed wall time reported as **370.84 s** and shutdown latency
    reported as **0.77 s**, with zero orphan collector processes reported.
  - Live dashboard reported as showing `API v1.0.0`, `API connected | Scan
    fresh · Capture fresh`, matching aggregate telemetry counts, and 0 console
    errors.

**Final independent audit (`8d984b3`):** No release-blocking findings.
103 backend tests passed (89.83% statement, 82.31% branch, 88.04% combined
coverage), 14 frontend tests passed, zero known dependency advisories at audit
time, and live database counts and accounting invariants were independently
verified.

**Limits:** Single home `/24` subnet, one physical Ethernet adapter, ~6.2-minute
window on the development host, ordinary uncontrolled traffic, and
`resolve_names = false`. Independent clean-machine installation and broader
hardware compatibility have not been validated. Passive spike/recovery
lifecycles remain covered by synthetic offline regressions.

## Potential resume-ready accomplishments

- Built IPv4 echo attribution that preserves raw capture accounting and
  supports comparison-only detection. Validated an adjusted baseline across
  12 live captures and seven scans with clean shutdown and SQLite integrity.
- Expanded backend regression coverage from 15 to 52 cases, including
  detection lifecycles, database migrations, API behavior, and configuration
  precedence. Measured 77.5% statement and 62.8% branch coverage.
- Built a repeatable offline packet-accounting benchmark that measures the
  cost of attribution and checks classification and raw counter equality.
- Added locked Windows CI verification and confirmed identical SHA-256
  digests for all 19 files from two independent local frontend builds.
