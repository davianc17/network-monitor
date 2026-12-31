---
name: docs-knowledge-transfer
description: >-
  Maintains Network Monitor's documentation, canonical AGENTS.md rules,
  docs/handoff.md, developer learning guides, and Mermaid architecture
  diagrams. Use when updating docs after a milestone or explaining how the
  system works.
---

# Documentation and Knowledge Transfer

## Rules

- Keep `AGENTS.md` as the single canonical project instruction source.
  `GEMINI.md` imports it; do not recreate `CLAUDE.md`.
- Ground all explanations, diagrams, and examples in the live source code.
  Explain *why* a mechanism works and its tradeoffs, not just line-by-line steps.
- Update `docs/handoff.md` after each milestone with:
  - Current branch and Git revision state.
  - Verified test/build results (never claim unrun checks passed).
  - Outstanding gates and approvals required next.
- Never publish live IP addresses, MAC addresses, packet captures, or secrets;
  use RFC 5737 documentation addresses (`192.0.2.x`) and LAA MACs (`02:00:00:...`).
- Keep `docs/benchmarks.md` append-only and preserve historical results.

## Verification

- Confirm all relative Markdown links resolve to existing files.
- Check Mermaid diagrams use valid syntax (`flowchart`, `sequenceDiagram`,
  `erDiagram`) and quote labels with special characters.
- Run `git diff --check` to catch whitespace issues.
