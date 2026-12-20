# Product scope

> Drafted 2026-12-13 from the planning conversation; the owner confirms or corrects at bootstrap. The assistant checks new requests against **Non-goals** and pushes back (AGENTS.md §3) when a request crosses one.

## Problem
Clarence (a 2011 iMac running Debian) is a working home entertainment server: media library, downloads, a custom hub ("Clarence Corner"), console libraries and Samsung TV / Android TV box control. It was built for one household, so everything is wired to that household: the categories (Series, Movies, Anime, Wii, PS3, Switch), HDMI inputs, the TV model, the PS3 address and the storage layout are written straight into the code and scripts.

The owner wants to run a similar server themselves and to let improvements flow both ways: "create a base version of the system so that updates/features can be pushed from me (imac-server) or clarence" (2026-12-13). Others won't have the same setup: "make stuff like the tv shows, movies, anime, games categories function like plugins since not everyone will have the same home entertainment system, same thing with the smart tv stuff, others might have a different set up" (2026-12-13).

## Users
- **The owner** (setup person of Clarence): will run their own install; machine not decided yet (2026-12-13).
- **Clarence's owner** and their assistant on Clarence: Clarence becomes an install of corner-server and can send changes back. **Not technical at all** (2026-12-17): they almost never use git or GitHub themselves; their LLM agent does that work. Once Clarence can start being replaced (Phase 2), they must not need a terminal or any dev tools: setup, updates and fixes happen in the hub, or through their agent.
- Each install's household uses the hub on TV, phone, tablet and laptop (D-pad friendly, dark, PWA).
- Private between these two parties (2026-12-13). Not public.

## What it does (in scope)
1. **Core** installs on a fresh Debian 13 machine: host setup (Docker, avahi, Samba, Tailscale logged out, firewall for private ranges), optional two-tier storage pool, Jellyfin, the hub shell (login, theme, admin), Homepage and Uptime Kuma.
2. **Modules** add features per install: `series`, `movies`, `anime` (needs `series`), `downloads` (qBittorrent, Prowlarr, FlareSolverr, Seerr), `games-wii`, `games-ps3` (ps3netsrv, SingStar), `games-switch`, `games-search` (Gamarr), `tv-samsung`, `launcher-android-tv`, `reading` (Kavita: manga, manhwa, comics; D-026), and hardware profiles (e.g. `imac`: power-on after outage, fan control where needed). The exact list is settled in the architecture.
3. Each install has **one site file** (which modules are on, names, hostnames, paths, HDMI inputs) and a `.env` for secrets. Nothing install-specific lives in the repo code.
4. Turning a module on or off adds or removes its containers, hub panel, API routes and settings, with no code edits.
5. **One shared repo.** Either install can propose a change (branch + PR); merged changes are released as tags; each install updates with one command that pulls, regenerates config, rebuilds and migrates.
6. **Clarence migrates onto corner-server** module by module, keeping its hub API addresses and database so the TV box launcher and Tizen relay keep working, with no lost features.

7. **Storefront (D-015: private for now, built to go public later):** themes, device setups (config + device lists), app presets and other personalisation exist as downloadable packs. Users browse them, install one as a starting point, customise it, and share their own. Owner: "configs can be shared and customised publicly".
8. **Setup wizard (D-016):** a new install, or a module turned on later, is set up by answering questions in the hub (with a text fallback). Answers can start from a pack. The wizard then configures the apps itself, so nobody has to open Sonarr, Seerr or qBittorrent to set them up.

## Non-goals
- Public release of the server code, other households' installs, or a multi-tenant/hosted service (for now). The storefront's public side is D-015.
- Port forwarding or Cloudflare Tunnel: remote access is Tailscale only (inherited from Clarence).
- Automatic installs of updates without that install's owner running the update (draft, confirm).
- Rewriting the apps themselves (Jellyfin, *arr, Gamarr): corner-server configures and wraps them.
- Changing Clarence before its owner agrees to each step.

## Success criteria
- A second install comes up from a blank Debian 13 machine with only the site file, `.env` and the install command, plus the apps' own first-run wizards.
- Clarence runs fully on corner-server with every current feature working (checklist from media-imac).
- A change made on one install reaches the other through a PR, a release and the update command.
- Turning a module off leaves no broken links, panels or containers.

## Constraints
- Free only (no paid services).
- Old hardware: 2011 i5 (no AVX2, no GPU transcoding to speak of), 16 GB RAM.
- Slow, lossy internet: builds must work offline where possible (bundled fonts, no build-time downloads).
- Debian 13 (trixie) hosts; Docker + Compose v2 plugin.
- No IPs, subnets or personal details baked into the repo.
- Clarence is live and belongs to its owner: changes there only with their consent; their assistant also commits there.

## What exists already
| Project | Path | Use | Decision |
|---|---|---|---|
| media-imac (Clarence) | `~/Documents/[01]code-projects/media-imac` (remote `clarence:media-imac` is the source of truth; GitHub copy TLaw763/media-imac is behind) | Docs, scripts, compose, hub (Next.js 16, React 19, `node:sqlite`), Android TV launcher, Tizen relay | **Hybrid** (D-010): fresh core; Clarence features ported into modules keeping API + DB compatibility |

Read-only: corner-server work never edits media-imac or Clarence without asking.

## Open questions
- Which machine runs the owner's own install (D-011).
- Clarence's owner's agreement to the migration and how they send changes (D-012).
- Update flow: manual command vs scheduled (D-013).
