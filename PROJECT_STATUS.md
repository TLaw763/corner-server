# Project status

> One screen. The assistant updates it whenever the state changes. Details live in the linked files.

**Last updated:** 2026-12-31

| | |
|---|---|
| **Project** | corner-server: a modular base for home entertainment servers like Clarence; core + per-household modules, one repo, updates to every install |
| **Status** | brook runs Debian 13 + host setup; `corner` CLI, hub, plugins, core services (T-020 `1005cdf`) and storage (T-021 `8e71f91`) merged; core services up on brook; storage + Samba share done (T-021); hub look and themes (T-023); `series` + `movies` with hub panels (T-024, rc.6 on brook); `downloads` module with Seerr requests and the hub's Request and Downloads (T-025 done, on brook with Clarence's public indexers); Home in the hub (T-035, hub `v0.1.0-rc.8` on brook) |
| **Phase** | Phase 1: Core + media on brook ([roadmap](docs/roadmap.md)); Phase 0 accepted 2026-12-17 ([gate](docs/phases/00-phase-gate.md)) |
| **Stack** | Next.js 16 hub + `node:sqlite`, Docker Compose profiles, `corner` CLI in Python stdlib (D-001) |
| **Runs on / hosting** | Debian 13 iMacs with Docker; releases = tags, code and hub image public on GitHub, no licence (D-008, D-021); manual update button (D-002, D-013) |
| **Repo** | https://github.com/TLaw763/corner-server (public since 2026-12-19, no licence) |

## In flight
- **T-042 backups** (`corner backup` / `restore`): on brook since 2026-12-25, nightly backups made on 2026-12-26 and 2026-12-27. No restore tried on brook yet ([note](docs/tasks/T-042.md)).
- **T-046 sign-in for the download apps**, optional, set in the hub's admin page (D-034): merged `5079198` (PR [#35](https://github.com/TLaw763/corner-server/pull/35)): on brook since 2026-12-29, off ([note](docs/tasks/T-046.md)).
- **T-058 shows without a TMDB id** open and can be requested (PR [#39](https://github.com/TLaw763/corner-server/pull/39)); **T-059 stuck downloads** have their own list (PR [#40](https://github.com/TLaw763/corner-server/pull/40)). Both on brook since 2026-12-29.
- **T-062 episode renaming and T-063 English subtitles only** (D-035): merged `83be109` (PR [#41](https://github.com/TLaw763/corner-server/pull/41)), waiting for a release; brook already has both settings, made by hand, plus new downloads first (T-064).
- **T-055 Docker waits for DNS at boot:** installed on brook, not through a reboot yet ([note](docs/tasks/T-055.md)).
- brook runs rc.12 (T-046, T-058, T-059). `corner up` there ends with a problem until EZTV, which Prowlarr dropped, is out of `site.toml` (T-060).

## Next up ([tracker](docs/tracker.md))
1. T-037 · First downloads show in Jellyfin: slice plan, then the code fix ([note](docs/tasks/T-037.md))
2. T-036 · Indexer picker in the hub: slice plan first
3. T-041 · Seerr and Sonarr season numbers that don't match: plan first

T-027 (update, rollback and the Update button) waits for the test restore (T-042) and T-048.

## Waiting on the owner
- On brook: the checklists in PR #39 and #40, and #35's (sign-in) when wanted
- brook: the go to take EZTV out of `cloudflare_indexers` and run `corner up` again
- brook: when to do the test restore (services stop briefly)
- On brook: #29's Home checklist (T-035), the anime audio choice (T-039, T-026)
- T-055: after brook's next reboot, check that the containers have DNS ([install 02](docs/install/02-host.md))
- T-012: Wi-Fi → NetworkManager on brook once a network cable is there
- PR #11's sign-in checklist, and the theme editor and live mood switch in a real browser
- Kuma password: change it, then `corner logins set kuma` again

## Known risks
- Hub parity: Clarence's hub can only switch once every feature it uses is ported; its assistant keeps adding features meanwhile.
- Clarence's owner is not technical at all: from Phase 2, no terminal or dev tools for them (D-009, T-030); D-018's root commands conflict.
- GitHub Actions is free only while the repo is public and uses standard runners (checked 2026-12-24; about 140 minutes in the 30 days before). If the repo goes private, the monthly free minutes apply again.
- Slow, lossy internet at the installs: image pulls must resume and builds must not fetch at build time.
