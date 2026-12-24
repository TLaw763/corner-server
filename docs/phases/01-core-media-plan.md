# Phase 1 plan: core + media on brook

> Approved 2026-12-17, owner: "looks good proceed :)". Phase goal and exit gate from [roadmap.md](../roadmap.md): brook runs corner-server for real; **exit:** the owner uses it for a week, and an update and a rollback both worked on it.
>
> Phase 1 is too big for one slice plan, so this file gives the **order of slices** (one PR each, about a day to two days each) and plans the **first slice in full**. Each later slice gets its own short plan in this folder before it starts, from [slice-plan.md](../templates/slice-plan.md), using the inventory (`docs/inventory.md`) refreshed from Clarence right before each port (inventory §10).

- **Decisions it depends on:** D-001 stack, D-002 prebuilt image + GHCR, D-003 data in `/srv/corner`, D-005 testing (layers 1+2 in CI, brook checklists), D-010 hybrid port, D-011/D-014 brook first, D-013 manual updates, D-016/D-018 wizard and root steps, D-019 plugins. All Accepted.
- **Rules that shape it:** R-002 (brook is the owner's real machine: the assistant only runs read-only checks there), R-004/R-005 (Clarence untouched in Phase 1; read-only source), R-006 (every sudo step is a command the owner runs).

## Slices, in order

| # | Item | What ships | Owner on brook | Why this order |
|---|---|---|---|---|
| 1 | **T-020 core compose + `corner up`** (planned in full below; includes T-017) | Core services in compose: hub (from GHCR), Jellyfin, Homepage, Uptime Kuma; `corner up`, `down`, `status`; hub.json in its own folder; GHCR login on the install | log in to GHCR once, `corner up`, open the hub and Jellyfin | Everything else runs inside this; also proves the hub reaches plugins by service name (the open T-015 risk) |
| 2 | T-021 storage on brook | `core/storage`: media folder tree per enabled module, optional two-tier pool + nightly mover (off by default), `corner doctor` storage checks | point `site.toml` at the media drive (owner handles the drive) | Jellyfin and the *arrs need real media paths before any media module |
| 3 | T-022 hub login, sessions, DB migrations | Login with a Jellyfin account (as Clarence), sessions table; one SQLite file with numbered migrations per module, Clarence's schema as the start (inventory §10) | sign in with their Jellyfin user | Admin, requests and per-user state all need a user |
| 4 | T-023 hub look + admin skeleton | Clarence's shell ported: top bar, clock, dock built from enabled modules, deck, theme tokens + moods (theme.css from them); `/admin` with version and module list | judge the look | The media panels go into this shell |
| 5 | T-024 `series` + `movies` modules | Sonarr/Radarr compose; `setup/` steps by API: root folders, quality preset (x264, no Remux), Jellyfin connection; hub panels: library, search, details | turn both on, see libraries | First real port; sets the pattern for `setup/` steps |
| 6 | T-025 `downloads` module | qBittorrent, Prowlarr, FlareSolverr, Seerr; setup: download client into the *arrs, Prowlarr app sync + public indexers, seeding limits, Seerr servers and profiles; request + activity in the hub | request a show, watch it download and land in Jellyfin | Needs series/movies to wire into |
| 7 | T-026 `anime` + `jellyfin-theme` | Anime profiles, separate client, audio preference; hub theme pushed into Jellyfin | pick dub/sub per show; see the theme in Jellyfin | Both build on 5 and 6 |
| 7b | T-042 backups (added 2026-12-24, [plan](T-042-backup-plan.md)) | `corner backup` / `restore`, nightly, on the install itself (D-032) | one sudo command for the nightly timer; one restore | T-027 can't roll back without it, and brook has no copies today |
| 8 | T-027 updates, backup, rollback | `corner update` / `rollback` / `backup`; user-level host bridge (request file → systemd path unit, D-013/D-018; never root, D-022); "update available" + Update button in admin | press Update, then roll back | Needs a real install with data to back up |
| 9 | T-028 install from blank Debian + phase gate | One runbook (`docs/install/`) from blank Debian to a working brook: Debian installer, then one command from the public install bundle (D-021), then the browser wizard; plus the agent runbook for Clarence's owner's assistant (`docs/handover/agent-runbook.md`, T-030), checked by reinstalling brook from blank Debian (no VM, D-014); week-of-use log | the week of use; an update and a rollback | Exit gate |

Small follow-up, any time: **T-018** GitHub Actions off Node 20 (`checkout@v5`, `setup-python@v6`, `setup-node@v5`).

Not in Phase 1 (Phase 2, roadmap): games modules, `tv-samsung`, `launcher-android-tv`, setup wizard in the hub, `corner adopt`, Clarence readiness. `skip-intro` (inventory §4) is optional and goes to Phase 2 unless the owner wants it sooner.

---

# Slice plan: T-020 core compose + `corner up` (includes T-017)

- **Tracker item / phase:** T-020 (+ T-017) · Phase 1
- **Decisions it depends on:** D-002, D-003, D-005, D-013, D-019 (Accepted)
- **Branch:** `feat/T-020-core-compose`

## Behaviour
- **Before:** `corner render` writes compose files, but nothing in the repo starts the core: the hub only runs by hand (`node server.js` or `docker run`), Jellyfin/Homepage/Kuma aren't in the repo, and `hub.json` sits next to `.env` in the data folder.
- **After:** on brook, `corner up` renders and starts the core (hub on port 80 → 3080, Jellyfin 8096, Homepage 3000, Kuma 3001) plus any enabled modules, in one compose project; `corner status` shows each service's state and health; `corner down` stops them. The hub container mounts only `<data>/hub/` (hub.json), never `.env`. A plugin's panel shows in the hub with the hub reaching it by service name.

## Changes
| Area | Files or components | What changes |
|---|---|---|
| core compose | new `core/compose/compose.yml`, `core/compose/core.toml` (core settings schema) | Services `hub` (`ghcr.io/tlaw763/corner-hub:${CORNER_CORE_VERSION}`, read-only root, non-root, `<data>/hub:/data:ro`, port `${CORNER_CORE__HUB_PORT}`→3080, healthcheck), `jellyfin` (linuxserver image, config volume, media read-only, port 8096), `homepage` (config folder generated by render, no docker.sock), `uptime-kuma` (`louislam/uptime-kuma:2`, own volume). Images from their registries pinned by tag; versions recorded in `context/environment.md`. |
| render | `cli/corner/render.py` | Includes the core compose file before modules; writes `hub.json` to `<data>/hub/hub.json` (T-017; the old path is removed with a note); writes Homepage's `services.yaml` from enabled modules (each module can add tiles later). |
| CLI | `cli/corner/up.py` (new), `cli/corner/__main__.py` | `corner up [--pull]`: render, then `docker compose --env-file corner.env -f compose.generated.yml -p <project> up -d`, wait for health, print the hub and Jellyfin addresses. `corner down`, `corner status` (from `docker compose ps --format json`). Commands are shown before running; nothing needs root (the owner is in the `docker` group from host setup). |
| GHCR | `docs/install/03-core.md` (new), `docs/process/releases.md` | Owner creates a fine-grained read-only token for the package once and runs `docker login ghcr.io` on brook; the token stays in Docker's credential store, not in the repo or `.env`. |
| site settings | `sites/examples/*`, `cli/corner/site.py` | `[core]` table: `hub_port` (default 80), `jellyfin_port`, `media_dir`; `version` pin optional (default: the checkout's `VERSION`). |
| CI | `.github/workflows/ci.yml`, new `scripts/ci-core-up.sh` | Builds the hub image locally (no GHCR in PR CI), renders the example site with the example plugin installed, runs `corner up` with the local image tag, checks: hub `/api/health` through the published port, hub reaches `http://example-plugin:8080` **by service name** (`/m/example-plugin/panel` → 200), Jellyfin `/health` → 200, Homepage and Kuma answer; then `corner down` leaves nothing running. Uses public.ecr.aws mirrors where an image exists there; the rest are pulled once per run (rate-limit risk noted below). |
| tests | `cli/tests/` | Render: core compose included first, hub.json in `hub/`, Homepage config, settings validation; `up`/`status` command building with a fake runner (no Docker). |
| docs | `cli/README.md`, `docs/architecture.md` (data layout), `docs/install/03-core.md`, `hub/README.md` | How to start the core; data folder layout with `hub/`. |

## Checks
- **Data or schema changes:** `hub.json` moves to `<data>/hub/`. No install runs the hub yet, so nothing to migrate; render removes a stale `<data>/hub.json`.
- **Security:** the hub mounts only its own folder read-only; it never sees `.env`. No Docker socket in any core container (Homepage without it, as on Clarence). Ports Docker publishes bypass ufw (noted in `core/host/setup.sh`): they answer on every network brook is on. Fine on the home LAN while the router forwards nothing to brook; *corrected 2026-12-17: this said "LAN only" before.* GHCR token read-only, stored by Docker, never printed.
- **Platforms:** brook (Debian 13, Docker, Compose 5.8.1); CI (ubuntu-latest). The Fedora laptop can't run `corner up` (no Compose provider); its unit tests use a fake runner.
- **Effect on existing users:** brook only; Clarence untouched (R-004/R-005).

## Risks
- **Docker Hub limits in CI** for images not on public.ecr.aws (Jellyfin, Homepage, Kuma): the run may get 429s. Mitigation: CI pulls them once per run; if it still fails, the core-up job uses GHCR copies of those images (lscr.io for Jellyfin), noted in gotchas. Noticed as a red CI job with `429`.
- **Port 80 on brook** may be taken (Cockpit is on 9090, so probably free); `hub_port` is a setting, and `corner up` checks the port first and says what holds it.
- **Wi-Fi on brook** (T-012 blocked): image pulls are slower; `corner up --pull` resumes, and pulls happen before anything is stopped.
- **Jellyfin on an i3**: first library scan is slow; nothing in this slice depends on it.

## Verification plan
- **Unit:** Python tests for render (core first, hub folder, Homepage config) and the up/down/status command lines.
- **Integration (CI):** `scripts/ci-core-up.sh` as above, including the plugin-by-service-name check that closes the T-015 risk.
- **Manual checklist (owner, brook):** `docker login ghcr.io` once; `cli/bin/corner up`; open `http://brook.local` (hub), `http://brook.local:8096` (Jellyfin first-run wizard), `:3000`, `:3001`; `corner status` all healthy; `corner module install` the example plugin, `corner up`, see its panel; `corner down`, all stopped.

## Rollback
Revert the PR. On brook: `corner down` stops everything; the data folder keeps app config volumes, so turning it back on loses nothing.

## Out of scope
Login, theme port and admin (T-022, T-023); storage pool (T-021); updates and the host bridge (T-027); Jellyfin libraries and users (set in Jellyfin's own first-run wizard for now; automated with the media modules).
