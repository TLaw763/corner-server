# Project status

> One screen. The assistant updates it whenever the state changes. Details live in the linked files.

**Last updated:** 2026-12-16

| | |
|---|---|
| **Project** | corner-server: a modular base for home entertainment servers like Clarence; core + per-household modules, one repo, updates to every install |
| **Status** | brook (first install) runs Debian 13 + host setup (PR #1, `331a751`); `corner` CLI not started |
| **Phase** | Phase 0: Foundations and spikes ([roadmap](docs/roadmap.md)) |
| **Stack** | Next.js 16 hub + `node:sqlite`, Docker Compose profiles, `corner` CLI in Python stdlib (D-001) |
| **Runs on / hosting** | Debian 13 iMacs with Docker; releases = tags, hub image from private GHCR; manual update button (D-002, D-013) |
| **Repo** | https://github.com/TLaw763/corner-server (private) |

## In flight
- ADR-0003 (module contract, wizard + network scan, packs): Proposed, waiting for the owner

## Next up (top 3; full list in [tracker](docs/tracker.md))
1. Owner approves ADR-0003 (T-003/T-009/T-010)
2. T-004: `corner` CLI skeleton (render, schema validation) + CI
3. T-005: hub shell skeleton with module registry

## Waiting on the owner (at home)
- Review `docs/inventory.md` (T-002) and ADR-0003
- T-012: Wi-Fi → NetworkManager on brook once a network cable is there
- D-005 testing strategy: accept or adjust

## Known risks
- Hub parity: Clarence's hub can only switch once every feature it uses is ported; its assistant keeps adding features meanwhile.
- Clarence's owner is not a developer: every step there must be one button or one command (R-004).
- GitHub Actions free minutes (2,000/month private) and GHCR storage for hub images.
- Slow, lossy internet at the installs: image pulls must resume and builds must not fetch at build time.
