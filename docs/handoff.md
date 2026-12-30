# Engineering handoff

Use [AGENTS.md](../AGENTS.md) for canonical project instructions,
[benchmarks.md](benchmarks.md) for prior measurements, and
[release-readiness.md](release-readiness.md) for the v1.0 checklist.

## Candidate status

This is the source-publication handoff, without a v1.0 tag or release.
Use `git rev-parse HEAD` and `git status --short --branch` to identify the
published revision and worktree state. The earlier hosted workflow
[52625092559](https://github.com/davianc17/network-monitor/actions/runs/52625092559)
passed for `e1e1d4d`. It predates the current candidate.

The candidate includes idempotent device-change events, bounded service
shutdown and fatal exit handling, independent API readiness and telemetry
freshness, an offline smoke runner, a synthetic SQLite backup and restore
rehearsal, and a read-only retention preview. New observations record the
effective cadence, including CLI overrides. Older rows use API configuration.
Windows Ctrl+Break now invokes launcher child cleanup. Raw metrics still
drive alerts. Adjusted detection remains comparison-only.

## Verified before publication

- All 73 backend tests passed with 78.0% combined coverage. Ruff, dependency
  checks, offline smoke, frontend lint, TypeScript, and production build
  passed. Existing frontend and Starlette warnings remain.
- The SQLite rehearsal verified 55 synthetic rows across nine tables, alert
  acknowledgment, an asset label committed in WAL, attribution, integrity,
  and foreign keys.
- An offline Windows Ctrl+Break test verified cleanup with a synthetic child.
  It did not exercise live Npcap shutdown. Historical benchmarks are preserved.

## Remaining release gates

1. Check both hosted Windows CI jobs for the published candidate and record
   their run URL and conclusions. Local verification is complete.
2. Obtain separate confirmation of the adapter and authorized subnet before
   live traffic. Use the [isolated live procedure](release-readiness.md#live-network-smoke-procedure)
   with shared TOML and a disposable database. Verify Npcap access, discovery,
   capture and attribution, dashboard status, shutdown, and SQLite integrity.
3. Confirm the loopback-only release scope and finalize packaging and notes
   before considering a v1.0 tag or release. Retention remains read-only.
