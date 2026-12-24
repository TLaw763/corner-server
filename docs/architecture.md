# Architecture

> First draft 2026-12-13 from D-001 to D-014. Update it in the same PR as any structural change.

## Overview
corner-server is one repo that turns a Debian 13 machine into a home entertainment server. A small **core** is always installed. Everything household-specific is a **module** that an install turns on in its own `site.toml`. A Python command, `corner`, reads `site.toml`, renders the files Docker and the hub need, and installs, updates or rolls back. The hub (the "Clarence Corner" web app) ships every module's code in one prebuilt image and shows only the modules the install has turned on.

```
site.toml + .env (per install, in the data folder)
        │
   corner render ──► compose.generated.yml (includes each module's compose.yml)
        │         ├► corner.env (COMPOSE_PROFILES + CORNER_* settings) ──► docker compose --env-file corner.env up
        │         ├► hub/hub.json (enabled modules + their settings) ──► hub container reads it (only that folder)
        │         └► homepage/*.yaml (dashboard tiles)              ──► Homepage
   corner up ──► render → make app folders → check ports → docker compose up -d → wait for health
        │
   corner update ──► fetch release tag → back up → render → pull images → up → health check → (rollback)
```

## Repo layout (planned)
```
cli/corner/            Python 3.11+ stdlib only; check, render, modules today (T-004, cli/README.md); later install, doctor, update, rollback, backup, adopt
cli/bin/corner         entry point, runs the package from the checkout
core/host/             Debian setup: setup.sh (packages, never sleep, updates, avahi, firewall for private ranges, Docker, Tailscale logged out), network-to-nm.sh; Samba comes with storage
core/storage/          optional two-tier pool (mergerfs SSD + HDD) and nightly mover
core/module.toml, core/compose.yml   core services, always on (T-020): hub (GHCR), Jellyfin, Homepage, Uptime Kuma; settings in site.toml [core]
modules/<id>/
  module.toml          id, name, version, requires, services, settings (schema + defaults), hub panels, host units
  compose.yml          services, each with `profiles: ["<id>"]`
  setup/               idempotent configure steps (API calls into the apps)
  hub/                 TypeScript: panel components, API handlers, DB migrations
  README.md            what it does, settings, what the household needs (devices, accounts)
hardware/<profile>/    machine-specific fixes, e.g. imac (iMac11,x/12,x): power-on after outage; fan control when needed
hub/                   Next.js shell (T-005, hub/README.md); imports hub/src/generated/registry.ts, written by `corner hub-registry` from modules' [hub] entry
package.json           npm workspace root (hub), so modules/*/hub code resolves the hub's dependencies
apps/                  android-tv-launcher, tizen-relay (built in CI, installed per household)
sites/examples/        sample site.toml files + example modules for CI; never a real install
VERSION                core version; modules declare `core = ">=0.1 <1.0"` against it
```

## Modules (first cut; settled in T-002)
| Module | Brings | Needs |
|---|---|---|
| `series` | Sonarr, Series panel | core |
| `movies` | Radarr, Movies panel | core |
| `anime` | Sonarr anime folder, tag, audio profiles + client; Jellyfin Anime library; Anime panel. No containers | `series` |
| `downloads` | qBittorrent, Prowlarr, FlareSolverr, Seerr, requests + activity | one of series/movies |
| `games-search` | Gamarr, game search + queue | `downloads` |
| `games-wii` | Wii/GameCube library, drive prep | core |
| `games-ps3` | ps3netsrv, PS3 library, direct link, SingStar | core |
| `games-switch` | Switch panel | core |
| `tv-samsung` | Samsung LAN control, button redirect, reconnect | core |
| `launcher-android-tv` | Android TV box launcher + relay endpoints | `tv-samsung` (for HDMI switching) |
| `jellyfin-theme` | hub theme pushed into Jellyfin | core |
| `reading` | Kavita as the library, our own reader in the hub: manga, manhwa, comics, ebooks; private, off by default (D-026, Phase 2) | core |
| hardware `imac` | power-on after outage (iMac11,x/12,x); fan control only where the drive fan runs flat out | — |

Settings that are household values today (HDMI numbers, console addresses, names like "Clarence Corner", TV model) become module settings in `site.toml`.

## Setup wizard and storefront (D-015, D-016, D-017; detail in ADR-0003)
- `corner scan` (host, via bridge or terminal) finds devices on the local network and pre-fills the wizard with suggested modules and answers; suggestions only.
- Each module's `module.toml` declares its settings as a schema: label, help, type, default, validation, `secret` flag, optional auto-detect (e.g. find a Samsung TV on the LAN, list drives).
- The hub's wizard renders that schema: first run (pick a device setup pack or modules, answer each module's questions) and per module when turned on later. `corner setup` asks the same questions in a terminal.
- **Apply:** answers go through the host bridge to `site.toml` (settings) and `.env` (secrets); `corner apply` renders, starts the module's containers and runs its `setup/` steps (app config by API), reporting progress back to the wizard.
- **Packs** are pre-filled answers plus assets: theme packs (tokens, backdrop layers, font), device setup packs (modules + settings), app preset packs (per-module settings), launcher layouts. A pack never holds secrets, addresses or household names; the wizard asks for those. Catalog: private for now, shaped so it can move to a public repo (D-015).

## How the hub loads modules
- Next.js can't add routes at runtime, so **built-in** modules' code is compiled into the one image (D-002) and switched on or off at runtime by `hub.json`.
- **Service modules** (D-019, T-015) can be installed at runtime: their UI and API run in their own container; the hub proxies `/api/m/<id>/…` to it and frames its panels with the hub's theme tokens. No plugin code runs in the hub process. `corner module install` puts them in `<data_dir>/modules/<id>` after checking their compose file against the plugin rules (no privileges, no host paths but their own, only their own settings): [writing a plugin](modules/writing-a-plugin.md).
- Panels: the deck and Home sections come from the module registry, filtered by `hub.json`. Home (T-035, D-031) is the core's own dock item, in the middle of the dock and the hub's landing page: the person's Continue watching, Next up and Recently added from Jellyfin, then modules' `home` sections (`downloads`: Downloading now, Your requests). Details: `hub/README.md`.
- API: module handlers mount under `/api/m/<module>/…`. Paths Clarence's devices already call (`/api/tv/launcher`, `/api/tv/relay`, …) stay as thin aliases so the TV box and Tizen app keep working (D-010).
- Database: one SQLite file (`/state/hub.db`, `node:sqlite`); each module owns its tables and ships numbered migrations (`hub/src/core/migrations.ts`, run once at start by `hub/src/instrumentation-node.ts`; a failed one stops the hub); Clarence's existing tables are the starting schema, not renamed.
- Sign-in (T-022): Jellyfin accounts (`/Users/AuthenticateByName`), Jellyfin admins are hub admins. Sessions: random token in an httpOnly cookie `corner_session`, the database keeps an HMAC of it (key `session.key`, made on first start), 90 days. Hub pages and built-in module APIs need a session; `/api/health` and `/api/theme.css` don't. Plugins get the user in `X-Corner-*` headers when the cookie came along, but aren't gated yet (T-031). Same API paths as Clarence: `/api/auth/login`, `/logout`, `/me`.

## Data (D-003)
Per install, outside the repo, default `/srv/corner` (Clarence keeps `/srv/apps/entertainment`): `site.toml`, `.env` (secrets), rendered files (`corner.env`, `compose.generated.yml`, `hub/hub.json`, `homepage/`), app data in `apps/<app>/` (bind mounts written as the install's user), installed plugins in `modules/`, the hub's database and session key in `apps/hub/` (T-022), later `backups/`. No registry login: the hub image is public (D-021). The hub container sees only `hub/` (read-only) and `apps/hub/` (its state). Every update backs up the hub DB and the config files the enabled modules list before changing anything.

Media live in one folder, `[core] media_dir` (default `/srv/media`; on brook the system disk, D-020). Modules list the folders they need inside it (`[storage] media`, e.g. `tv`, `downloads/tv`), the same tree as Clarence's, so downloads and library share a filesystem and downloads are hardlinked. `corner doctor` checks folders and free space; `corner up` refuses when a disk is nearly full. On the LAN the media folder is a Samba share (`core/host/setup.sh samba`). The two-tier pool and mover from Clarence wait for a second drive (T-029).

## Releases and updates (D-002, D-013)
- PR → `main`; a release is a git tag `v<VERSION>`. CI builds the hub image (`hub/Dockerfile`) into GHCR as `ghcr.io/tlaw763/corner-hub` (public, like the repo, D-008/D-021), then pulls and checks it (T-006, `docs/process/releases.md`). Android/Tizen app builds get attached later.
- The hub admin page shows "update available" (it compares its version with the latest tag). **Update** writes a request file; a systemd path unit on the host runs `corner update` (same pattern as Clarence's reconnect bridge). Nothing updates on its own.
- `corner update` keeps the previous tag and backup, and `corner rollback` restores both in one step.

## Clarence migration (R-004, D-010, D-012)
- `corner adopt` reads Clarence's live compose file, `.env` paths and hub DB, and writes a `site.toml` that reproduces it: same compose project name (`entertainment`) and container names, same volumes, so the apps don't notice.
- Services and host units move module by module. The hub can switch only once every feature Clarence uses is ported (parity checklist from T-002), and switching back means pointing at the previous image.
- Dry run first against a copy of Clarence's config on the owner's iMac. Nothing on Clarence changes until the owner says go.

## External services
GitHub (repo, Actions, GHCR) only for releases; installs keep running if GitHub is down (they just can't update). Apps' own sources (indexers, TMDB, GameTDB) as today. Remote access: Tailscale, each install's own account.

## Shape that keeps it testable
- `corner` keeps pure functions (parse site.toml, resolve module dependencies, render compose/hub.json) apart from the parts that run commands; those are unit-tested against sample sites.
- Hub module logic sits behind thin adapters for each app's API, so tests use fixtures instead of live servers.

## Environments and deployment
- Development: the owner's Fedora MacBook (Podman, no Docker; CI does the Docker-based checks).
- First real install: the owner's Debian iMac (D-011, D-014). Then Clarence (Phase 3).
