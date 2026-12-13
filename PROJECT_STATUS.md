# Project status

> One screen. The assistant updates it whenever the state changes. Details live in the linked files.

**Last updated:** 2026-12-13

| | |
|---|---|
| **Project** | corner-server: a modular base for home entertainment servers like Clarence; core + per-household modules, one repo, updates to every install |
| **Status** | Bootstrapped 2026-12-13; no code yet |
| **Phase** | Phase 0: Foundations and spikes ([roadmap](docs/roadmap.md)) |
| **Stack** | Next.js 16 hub + `node:sqlite`, Docker Compose profiles, `corner` CLI in Python stdlib (D-001) |
| **Runs on / hosting** | Debian 13 iMacs with Docker; releases = tags, hub image from private GHCR; manual update button (D-002, D-013) |
| **Repo** | https://github.com/TLaw763/corner-server (private) |

## In flight
- _none_

## Next up (top 3; full list in [tracker](docs/tracker.md))
1. T-002: Clarence feature inventory (read-only)
2. T-003: Module contract (`module.toml`)
3. T-004: `corner` CLI skeleton + CI

## Waiting on the owner
- T-007: which Debian iMac is the first install (D-011)
- T-008: confirm kit rules R-001 to R-003
- D-005 testing strategy: Proposed, accept or adjust

## Known risks
- Hub parity: Clarence's hub can only switch once every feature it uses is ported; its assistant keeps adding features meanwhile.
- Clarence's owner is not a developer: every step there must be one button or one command (R-004).
- GitHub Actions free minutes (2,000/month private) and GHCR storage for hub images.
- Slow, lossy internet at the installs: image pulls must resume and builds must not fetch at build time.
