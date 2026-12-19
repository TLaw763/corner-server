# Project status

> One screen. The assistant updates it whenever the state changes. Details live in the linked files.

**Last updated:** 2026-12-17

| | |
|---|---|
| **Project** | corner-server: a modular base for home entertainment servers like Clarence; core + per-household modules, one repo, updates to every install |
| **Status** | brook runs Debian 13 + host setup; `corner` CLI, hub, plugins, core services (T-020 `1005cdf`) and storage (T-021 `8e71f91`) merged; not yet started on brook |
| **Phase** | Phase 1: Core + media on brook ([roadmap](docs/roadmap.md)); Phase 0 accepted 2026-12-17 ([gate](docs/phases/00-phase-gate.md)) |
| **Stack** | Next.js 16 hub + `node:sqlite`, Docker Compose profiles, `corner` CLI in Python stdlib (D-001) |
| **Runs on / hosting** | Debian 13 iMacs with Docker; releases = tags, code and hub image public on GitHub, no licence (D-008, D-021); manual update button (D-002, D-013) |
| **Repo** | https://github.com/TLaw763/corner-server (public since 2026-12-19, no licence) |

## In flight
- No PRs open. T-020 (`1005cdf`) and T-021 (`8e71f91`) merged; both wait for the owner's install 03/04 run on brook (parked 2026-12-17 night).
- D-021 (Proposed): public hub image so installs need no GitHub token; waiting for the owner's input.

## Next up (top 3; full list in [tracker](docs/tracker.md))
1. Owner: input + D-021, then run `docs/install/03-core.md` on brook (core services up)
2. T-021 storage (system disk, D-020): merged 2026-12-17 as 8e71f91; owner runs install 04 (`corner doctor`, Samba) after install 03
3. T-030: no-terminal path for Clarence's owner (D-009), before T-027/Phase 2; then T-022 hub login

## Waiting on the owner (at home)
- T-012: Wi-Fi → NetworkManager on brook once a network cable is there

## Known risks
- Hub parity: Clarence's hub can only switch once every feature it uses is ported; its assistant keeps adding features meanwhile.
- Clarence's owner is not technical at all: from Phase 2, no terminal or dev tools for them (D-009, T-030); D-018's root commands conflict.
- GitHub Actions free minutes (2,000/month private) and GHCR storage for hub images.
- Slow, lossy internet at the installs: image pulls must resume and builds must not fetch at build time.
