# Changelog

All notable changes to Network Monitor are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project uses semantic versioning.

## [1.0.0-rc.1] — Unreleased

Integrated release candidate combining the engineering-quality refactor
(`17351f3`), backend audit (`audit/backend` at `f99c7d0`), and frontend
reliability/testing/deployment track (`release/frontend` at `de0a4b3`).
Hosted CI on the integrated candidate and authorized live Windows/Npcap
acceptance remain pending before tagging `v1.0.0`.

### Added
- Native Windows deployment guide in [docs/deployment.md](docs/deployment.md).
- Automated frontend regression suite using Vitest, React Testing Library,
  `jest-dom`, and `jsdom` (6 test files, 14 tests; `npm.cmd test`), added
  to `.github/workflows/ci.yml` in the Windows frontend job.
- Route-level React `ErrorBoundary` wrapping lazy-loaded dashboard routes
  with reset-on-navigation and Try again / Reload page recovery.
- Accessibility improvements: skip-to-main-content link, `#main-content`
  landmark, `aria-label` navigation and action buttons, `role="status"` /
  `aria-live="polite"` API status indicator, and `aria-sort` on sortable
  traffic table headers.
- Backend regression tests covering alert state protection, adapter
  selection with IPv6 gateway continuations, malformed ARP handling, outer
  header flow accounting, 64-bit SQLite row ID bounds, and atomic asset
  label updates (`97` baseline → `103` backend tests).

### Changed
- **Backend alert integrity:** Historical active scans can no longer resolve
  or reopen newer latency/reachability alerts; active and passive
  evaluations verify latest-observation status and perform baseline reads
  and alert writes within single SQLite write transactions.
- **Adapter selection and ARP:** Windows adapter selection validates IPv4
  address, contiguous subnet mask, and IPv4 gateway (including IPv4
  continuation after IPv6 gateway); malformed ARP addresses and headers
  are skipped.
- **Flow accounting:** Packet classification and flow aggregation use the
  outer network header and its transport layer so encapsulated and
  ICMP-quoted packets do not override outer ports or DNS classification.
  IPv6 extension-header transport remains supported.
- **API correctness:** Out-of-range integer resource IDs outside SQLite's
  signed 64-bit range return HTTP `404` instead of raising database errors.
  `PATCH /api/assets/{asset_id}/label` uses `UPDATE ... RETURNING *` via
  `label_asset_and_get()` for atomic read-after-write.
- **Frontend reliability:** Guarded `formatBytes`, `formatRate`,
  `formatDate`, and `formatTime` against non-finite, negative, sub-1, and
  invalid values. Extracted FastAPI `{ "detail": "..." }` messages safely
  on non-OK responses. Stopped rendering stale API version when status query
  errors. Preserved selected `protocolFilter` as `(0)` across capture
  switches. Reset label mutation errors on Edit cancel / Escape.

### Security & Privacy
- API remains loopback-only (`127.0.0.1`) with no authentication.
- Raw telemetry continues to drive passive alerts; adjusted metrics remain
  comparison-only.
- No packet payloads or operational databases are collected or committed.

### Known Limitations
- Large subnets eagerly allocate host lists and futures during scanning.
- Windows adapter parsing relies on English-language `ipconfig` output.
- Telemetry persists before downstream asset/alert post-processing, so a
  later failure can leave stored scans or captures without derived state.
- Switched Ethernet packet capture is adapter-visible only, not
  network-wide surveillance.
- Retention is unlimited by default; `python -m retention` is read-only.
- Hosted Windows CI on the integrated candidate and authorized live
  Windows/Npcap acceptance have not yet been executed.
