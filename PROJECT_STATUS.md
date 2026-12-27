# Project status

> One screen. The assistant updates it whenever the state changes. Details live in the linked files.

**Last updated:** 2026-12-25

| | |
|---|---|
| **Project** | corner-server: a modular base for home entertainment servers like Clarence; core + per-household modules, one repo, updates to every install |
| **Status** | brook runs Debian 13 + host setup; `corner` CLI, hub, plugins, core services (T-020 `1005cdf`) and storage (T-021 `8e71f91`) merged; core services up on brook; storage + Samba share done (T-021); hub look and themes (T-023); `series` + `movies` with hub panels (T-024, rc.6 on brook); `downloads` module with Seerr requests and the hub's Request and Downloads (T-025 done, on brook with Clarence's public indexers); Home in the hub (T-035, hub `v0.1.0-rc.8` on brook) |
| **Phase** | Phase 1: Core + media on brook ([roadmap](docs/roadmap.md)); Phase 0 accepted 2026-12-17 ([gate](docs/phases/00-phase-gate.md)) |
| **Stack** | Next.js 16 hub + `node:sqlite`, Docker Compose profiles, `corner` CLI in Python stdlib (D-001) |
| **Runs on / hosting** | Debian 13 iMacs with Docker; releases = tags, code and hub image public on GitHub, no licence (D-008, D-021); manual update button (D-002, D-013) |
| **Repo** | https://github.com/TLaw763/corner-server (public since 2026-12-19, no licence) |

## In flight
- **T-042 backups** (`corner backup` / `restore`): on brook since 2026-12-25, first backup made (21 MB, 3 s). The nightly run is on (04:15, first due 2026-12-26); no restore tried on brook yet.
- **T-046 sign-in for the download apps**, optional, set in the hub's admin page (D-034): merged `5079198` (PR [#35](https://github.com/TLaw763/corner-server/pull/35)); in no release yet, so not on brook.
- brook runs rc.11 (T-042 backups, T-040 requests still looking).

## Next up (top 3; full list in [tracker](docs/tracker.md))
1. The test restore on brook (closes T-042), when the owner says it's a good moment
2. T-037 (first downloads show in Jellyfin): code fix
3. T-027 update, rollback and the Update button (needs T-042 and T-048)

## Waiting on the owner
- T-046: the go for a release and brook (after the test restore), then the checklist in PR #35
- brook: when to do the test restore (services stop briefly)
- On brook: #29's Home checklist (T-035), the anime audio choice (T-039, T-026)
- T-055: after brook's next reboot, check that the containers have DNS ([install 02](docs/install/02-host.md))
- T-012: Wi-Fi → NetworkManager on brook once a network cable is there
- Kuma password: change it, then `corner logins set kuma` again

## Known risks
- Hub parity: Clarence's hub can only switch once every feature it uses is ported; its assistant keeps adding features meanwhile.
- Clarence's owner is not technical at all: from Phase 2, no terminal or dev tools for them (D-009, T-030); D-018's root commands conflict.
- GitHub Actions is free only while the repo is public and uses standard runners (checked 2026-12-24; about 140 minutes in the 30 days before). If the repo goes private, the monthly free minutes apply again.
- Slow, lossy internet at the installs: image pulls must resume and builds must not fetch at build time.
