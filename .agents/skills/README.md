# Network Monitor Agent Skills

Project-local skills live under `.agents/skills/<skill-name>/SKILL.md` using the
open Agent Skills standard (`SKILL.md` with YAML `name` and `description`
frontmatter). They complement [AGENTS.md](../../AGENTS.md), which remains the
single canonical source of project rules and constraints.

## Skill catalog

| Skill | Purpose |
| --- | --- |
| `architecture-review` | Module boundary, coupling, and maintainability audits |
| `python-backend` | Backend Python, FastAPI, TOML config, and CLI conventions |
| `react-typescript` | React/TypeScript dashboard, TanStack Query, and `oxlint` checks |
| `networking-packet-capture` | IPv4 subnetting, ICMP/ARP, Scapy/Npcap, and echo attribution |
| `concurrency-thread-safety` | Worker lifecycle, locks, `stop_event`, shutdown, and signals |
| `database-migrations` | SQLite WAL, foreign keys, additive migrations, and backups |
| `statistical-detection` | Active hysteresis and passive median/MAD baseline invariants |
| `testing-regression` | `unittest` fixtures, temporary DBs, mocking, and coverage |
| `security-dependency-audit` | Loopback/CORS, subprocess safety, privacy, and package audits |
| `docs-knowledge-transfer` | Learning guide, Mermaid diagrams, and `docs/handoff.md` updates |
| `release-benchmarking` | Offline smoke, restore rehearsal, retention preview, and benchmarks |

## Discovery, invocation, and cross-agent compatibility

- **Progressive disclosure**: At startup, compatible agents index only each
  skill's `name` and `description`. The full `SKILL.md` body loads on demand
  when a task matches the description or the user invokes it explicitly.
- **Antigravity**: Verified via the built-in `agy-customizations` skill guide.
  Automatically traverses workspace `.agents/skills/*/SKILL.md` from the
  current working directory to the repository root.
- **Gemini CLI**: Supports the open Agent Skills specification and recognizes
  `.agents/skills/` as a standard workspace discovery alias alongside
  `.gemini/skills/` (verified against Gemini CLI documentation).
- **OpenAI Codex**: Supports the open `AGENTS.md` + `SKILL.md` / `.agents/skills/`
  ecosystem convention (verified against published Agent Skills docs).
- **External skills**: No third-party skills or remote installation scripts were
  installed. Before adding external skills, inspect all scripts, permissions,
  and dependencies and obtain explicit approval.
