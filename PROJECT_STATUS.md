# Project status

> One screen. The assistant updates it whenever the state changes. Details live in the linked files.

**Last updated:** 2026-12-17

| | |
|---|---|
| **Project** | corner-server: a modular base for home entertainment servers like Clarence; core + per-household modules, one repo, updates to every install |
| **Status** | brook runs Debian 13 + host setup and screen blank; `corner` CLI, hub shell, hub image (v0.1.0-rc.1 released) and plugins (T-015: installs + hub proxy, PR #7 `4650c50`) merged; Phase 0 build items done |
| **Phase** | Phase 1: Core + media on brook ([roadmap](docs/roadmap.md)); Phase 0 accepted 2026-12-17 ([gate](docs/phases/00-phase-gate.md)) |
| **Stack** | Next.js 16 hub + `node:sqlite`, Docker Compose profiles, `corner` CLI in Python stdlib (D-001) |
| **Runs on / hosting** | Debian 13 iMacs with Docker; releases = tags, hub image from private GHCR; manual update button (D-002, D-013) |
| **Repo** | https://github.com/TLaw763/corner-server (private) |

## In flight
- PR #8 T-020 core services + `corner up` (+ T-017): CI green, review fixes in, waits for the owner's merge

## Next up (top 3; full list in [tracker](docs/tracker.md))
1. Merge PR #8, then the owner runs `docs/install/03-core.md` on brook
2. T-021 storage on brook (slice plan first; which disk is the media drive?)
3. Owner: check `corner-hub` package is Private on GitHub

## Waiting on the owner (at home)
- T-012: Wi-Fi → NetworkManager on brook once a network cable is there

## Known risks
- Hub parity: Clarence's hub can only switch once every feature it uses is ported; its assistant keeps adding features meanwhile.
- Clarence's owner is not a developer: every step there must be one button or one command (R-004).
- GitHub Actions free minutes (2,000/month private) and GHCR storage for hub images.
- Slow, lossy internet at the installs: image pulls must resume and builds must not fetch at build time.
