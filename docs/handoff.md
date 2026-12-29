# Engineering handoff

Closed out December 29, 2026. Start at the repository root in the existing
worktree. Read [AGENTS.md](../AGENTS.md) for project instructions, architectural
decisions, verified progress, and the roadmap. Use [benchmarks.md](benchmarks.md)
for quantitative history and measurement methods.

## Current milestone

The GitHub Actions verification workflow is implemented and was exercised
locally on Windows. Its first hosted run is pending publication of the
workflow. Deployment architecture, the next roadmap milestone, has not started.

- Traffic attribution and optional TOML configuration are already on
  `origin/main`. Service-generated IPv4 echo attribution preserves raw
  telemetry. Raw metrics still drive alerts, and adjusted metrics remain
  comparison-only.
- The uncommitted regression suite covers scanner and adapter behavior,
  detection confirmation and recovery, asset and database persistence,
  configuration, attribution fallback, and API behavior. CI adds locked
  installs, lint, tests and coverage, frontend type checking and builds,
  and dependency audits.
- The synthetic packet benchmark and its measured overhead are preserved.
  The CI work did not change the attribution implementation.

## Git snapshot and recent files

`main` and the local `origin/main` tracking ref both point at
`223816e8228b463689b1f60e0b4445b17f21fc6c`
(`Load validated TOML configuration with CLI overrides`). The previous commit
is `fe50999` (`Attribute service-generated ICMP traffic in passive captures`).
There are no staged files. The following work is local and uncommitted:

| Area | Modified tracked files | New files |
| --- | --- | --- |
| CI, dependencies, and coverage | `.gitignore` | `.github/workflows/ci.yml`, `.coveragerc`, `requirements-ci.txt`, `requirements-dev.txt` |
| Regression suite | `tests/test_config.py`, `tests/test_probe_attribution.py`, `tests/test_traffic_attribution.py` | `tests/db_support.py`, `tests/packet_support.py`, `tests/test_api.py`, `tests/test_cli.py`, `tests/test_detection.py`, `tests/test_network.py`, `tests/test_persistence.py`, `tests/test_scanner.py`, `tests/test_service.py` |
| Benchmark and documentation | `AGENTS.md`, `README.md` | `benchmarks/packet_accounting.py`, `docs/benchmarks.md`, `docs/handoff.md`, `CLAUDE.md`, `GEMINI.md` |

The newest regression cases are in `tests/test_config.py` (invalid TOML stops CLI
dispatch) and `tests/test_persistence.py` (a failed legacy migration preserves
the original SQLite schema and rows). The newest CI files are
`.github/workflows/ci.yml` and `requirements-ci.txt`. Use `git status --short
--branch -uall` to refresh this snapshot. A fresh checkout of `223816e` only
has the committed milestones, so use the existing worktree to continue the
CI, testing, benchmark, and handoff changes.

The closeout reviewed the pending paths and scanned their text for common
credential formats, private addresses, and artifact paths. The address
flagged for review was an offline subnet calculation fixture. No credentials,
private telemetry, databases, logs, or generated artifacts were identified
in the pending files. Local data, coverage output, virtual environments,
dependencies, caches, and frontend build output are ignored.

## Latest verification

The most recent full checks used Windows x64, Python 3.12.10, Node.js 26.15.1,
and npm 11.21.3. The complete setup and commands are in
[README.md](../README.md#continuous-integration). With the Windows lock installed
in an isolated virtual environment, the backend checks were:

```powershell
$ciPython = ".venv\ci-local\Scripts\python.exe"
$env:PYTHONPATH = "src"
& $ciPython -m pip install --dry-run --no-index -r requirements-dev.txt
& $ciPython -m pip check
& $ciPython -m ruff check --select E9,F63,F7,F82 src tests benchmarks run.py
& $ciPython -B -m coverage run -m unittest discover -s tests -v
& $ciPython -B -m coverage report
& $ciPython -m pip_audit --require-hashes --disable-pip -r requirements-ci.txt
```

The backend ran 54 tests, with 53 passes and one expected failure for
device-change alert replay. Combined coverage was 74.1%. Dependency consistency,
lint, and the advisory scan passed. For the frontend, run the following from
`frontend`. Use a clean copy for `npm ci` if the existing install must be kept.

```powershell
npm.cmd ci --no-audit
npm.cmd run lint -- src
npm.cmd run build
npm.cmd audit --audit-level=high
```

Two clean frontend builds passed and produced identical SHA-256 digests for
all 19 output files. Lint emitted six existing warnings per run. Neither
dependency audit returned a known advisory at verification time. The workflow
YAML parsed locally, and its trigger, permissions, runner, and action pin
checks passed. No hosted run occurred. The closeout checked both instruction
import targets, local handoff links, and `git diff --check`. It did not rerun
the backend suite or frontend build, start a service, or collect measurements.

## Process closeout

All session-started monitoring, build, and test operations had exited.
One older Node process was visible. Its command line could not be inspected
in this session, so it was left alone. There is no outstanding session-owned
operation to resume or stop.

## Outstanding bugs and limitations

- Replaying a scan can duplicate resolved `NEW_DEVICE` and `MAC_CHANGED`
  alerts. The suite marks that regression as an expected failure. Open-alert
  and passive replay have separate tests.
- Automated gaps include localized or multiline `ipconfig` output, full
  malformed-IPv4 validation, and more capture and enrichment paths.
- The actual Claude Code and Gemini CLI startup behavior was not tested
  locally because neither CLI was installed. The import syntax and paths
  were checked against their documentation.
- Attribution validation covers one live adapter and subnet for about six
  minutes. It does not establish recall, long-run stability, or live anomaly
  recovery. Historical benchmark results and their limits are in
  [benchmarks.md](benchmarks.md).

## Pending approvals and external dependencies

- Publishing the uncommitted work requires explicit commit and push approval.
  The first hosted workflow depends on GitHub Actions availability, the
  Windows runner, public dependency registries, and advisory feeds.
- The Python lock targets Windows x64 and CPython 3.12. Live capture requires
  Windows and Npcap. Offline verification uses synthetic fixtures and temporary
  SQLite databases.
- Live network runs, any change to the live alert metric basis, and substantial
  deployment changes are separate approval decisions.

## Recommended next steps

1. Run `git status --short --branch -uall` and `git diff --check`. Compare
   the result to the snapshot before editing. Preserve the local testing,
   benchmark, CI, and documentation changes.
2. Ask for approval to commit and publish the verification workflow and
   its supporting tests, lock, and documentation. Once approved, stage
   explicit files, review the staged diff for private telemetry and generated
   artifacts, then commit and push without force.
3. Observe both jobs in the first hosted run. If a job fails, reproduce the
   failing command with the pinned toolchain and inspect the job before
   expanding scope or changing production behavior.
4. Record the hosted result in `AGENTS.md`, `docs/benchmarks.md`, and this
   handoff. Stop before deployment work unless the user authorizes it. Keep
   the resolved device-change replay bug tracked until a fix is in scope.

## Suggested commit messages

- `Add backend regression tests and branch coverage reporting`
- `Add locked Windows CI verification and dependency audits`
- `Record attribution benchmarks and add cross-agent handoff`

Refresh this file after each milestone and before switching coding agents.
