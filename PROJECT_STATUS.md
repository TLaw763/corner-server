# Project status

> One screen. The assistant updates it whenever the state changes. Details live in the linked files.

**Last updated:** 2026-12-20

| | |
|---|---|
| **Project** | corner-server: a modular base for home entertainment servers like Clarence; core + per-household modules, one repo, updates to every install |
| **Status** | brook runs Debian 13 + host setup; `corner` CLI, hub, plugins, core services (T-020 `1005cdf`) and storage (T-021 `8e71f91`) merged; core services up on brook (hub rc.3: admin page, themes, Clarence theme active; T-023 done); storage + Samba share done (T-021) |
| **Phase** | Phase 1: Core + media on brook ([roadmap](docs/roadmap.md)); Phase 0 accepted 2026-12-17 ([gate](docs/phases/00-phase-gate.md)) |
| **Stack** | Next.js 16 hub + `node:sqlite`, Docker Compose profiles, `corner` CLI in Python stdlib (D-001) |
| **Runs on / hosting** | Debian 13 iMacs with Docker; releases = tags, code and hub image public on GitHub, no licence (D-008, D-021); manual update button (D-002, D-013) |
| **Repo** | https://github.com/TLaw763/corner-server (public since 2026-12-19, no licence) |

## In flight
- T-024 `series` + `movies`: A merged #19/#20, B series merged #21 `552301b`; C movies merged #22 `487fe5b`; series + movies on brook, verified 2026-12-20; D hub panels merged #23 `dd626c1` + layout fixes #24 `bce839f`, #25 `8bddbff`, tag `v0.1.0-rc.6`; owner to update brook (install 05 step 5).

## Next up (top 3; full list in [tracker](docs/tracker.md))
1. T-024 D: hub panels (library, search, details)
2. T-025 `downloads` module (needs T-024)
3. Owner: change the Kuma password, `corner logins set kuma` again

## Waiting on the owner (at home)
- T-012: Wi-Fi → NetworkManager on brook once a network cable is there

## Known risks
- Hub parity: Clarence's hub can only switch once every feature it uses is ported; its assistant keeps adding features meanwhile.
- Clarence's owner is not technical at all: from Phase 2, no terminal or dev tools for them (D-009, T-030); D-018's root commands conflict.
- GitHub Actions free minutes (2,000/month private) and GHCR storage for hub images.
- Slow, lossy internet at the installs: image pulls must resume and builds must not fetch at build time.
