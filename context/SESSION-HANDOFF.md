# Session handoff

**Last updated:** 2026-12-20 · **Latest session:** 2026-12-20 (night) T-024 dock fixes, T-025 downloads A–C, rc.7 (fedora)

> Rules for this file (assistant):
> - **First thing next session** always holds concrete, ordered steps (file, command, decision), never "continue the work".
> - Session blocks go newest first. Keep only the latest **two** here; move older ones to `docs/session-notes/YYYY-MM-DD-<topic>.md` and add a link under **Archive**.
> - Use absolute dates, PR numbers and commit SHAs. Record the owner's decisions in their own words (short quotes) *and* in the decision register.
> - Mark each item as **verified**, **not verified (why)** or **not done**.

## First thing next session

1. **Owner, on brook: install 06 steps 6 and 7** (`docs/install/06-downloads.md`). From the laptop, in bash:
   `git switch main && git pull --ff-only`, copy the files (the `tar … | ssh brook` line in step 1), `ssh brook .local/bin/corner up`, `ssh -t brook .local/bin/corner logins set seerr` (Jellyfin **admin** login), then `ssh brook 'sed -i "s/^hub_tag = .*/hub_tag = \"0.1.0-rc.7\"/" /srv/corner/site.toml'` and `ssh brook .local/bin/corner up`.
   It worked when `setup downloads/seerr: Seerr ready: …` appears and `hub` is healthy.
2. **Assistant, once the owner says it's done: check brook read-only.** Check:
   - `ssh brook docker ps --format '{{.Names}} {{.Image}} {{.Status}}'` shows `corner-hub:0.1.0-rc.7` healthy and seerr healthy;
   - `ssh brook .local/bin/corner logins seerr --check`;
   - the hub's env has a non-empty `SEERR_API_KEY`. Test for presence only; never print the value.

   Then the owner runs PR #28's 4-step checklist (request a film, request seasons, a non-admin's request waits, the Downloads view at desktop and phone width). Record the results in the tracker. **T-025 is then done.**
3. **Owner: indexers.** Prowlarr's names for the public sites go into `indexers = [...]` in `/srv/corner/site.toml` (`ssh -t brook nano /srv/corner/site.toml`), then `corner up` (D-027). Without them nothing downloads, and Prowlarr's health says "no indexers".
4. **Next slice: T-035, Clarence's Home dock item and home view** (continue watching, next up, recently added). The owner said: "Do the home view after downloads". It needs a slice plan first (`docs/templates/slice-plan.md`, AGENTS.md §5); look at Clarence's home in media-imac as a feature reference only. Then T-026 anime.
5. **Kuma password (owner, still open):** change it in Kuma, then run `ssh -t brook .local/bin/corner logins set kuma`, then `ssh brook .local/bin/corner logins kuma --check`.
6. **Still open:**
   - PR #11 sign-in checklist;
   - theme editor and live mood switch in a real browser;
   - T-018, any time;
   - T-012 / T-029, when hardware allows;
   - T-034 `reading` (Phase 2, D-026).

## Sessions

### 2026-12-20 (night): T-024 dock fixes, T-025 downloads A, B, C, hub rc.7 (fedora)

**Shipped**
- **T-024 follow-ups:**
  - #24 `bce839f`: footer in the shell's last row, dock on details pages; tag `v0.1.0-rc.5`.
  - #25 `8bddbff`: dock like Clarence's, a fixed glass bar at the bottom with icons; tag `v0.1.0-rc.6`. On brook, verified.
- **T-025 plan:** `2724492` (`docs/phases/T-025-downloads-plan.md`); decisions D-027 to D-030 in `0913c5c`.
- **T-025 A, #26 `de00ff3`:** the `downloads` module (qBittorrent 5.3.1, Prowlarr 3.1.0, FlareSolverr v3.5.2). Setup steps:
  - qBittorrent password (PBKDF2), written before the start;
  - qBittorrent settings;
  - download client in Sonarr and Radarr;
  - Prowlarr: indexers from `site.toml` and app sync.

  Module contract: `before_start` and `uses`.
- **T-025 B, #27 `e387a03`:** Seerr v3.5.2. Includes `corner logins set seerr` (D-029) and the step `40_seerr.py`: servers, libraries, Jellyfin users imported, admins approve (D-030).
- **T-025 C, #28 `a0ab8ab`:**
  - `hub/src/core/requests.ts`;
  - `POST /api/request`, `GET /api/activity`;
  - statuses and Request on search cards and details pages (a show's seasons as checkboxes);
  - Downloads dock item (`modules/downloads/hub/index.tsx`);
  - `SEERR_API_KEY` into the hub's env.

  Tag `v0.1.0-rc.7`, release run 50665797187 green. Install 06 step 7 added in `fabc243`.

**Verified**
- **brook, read-only after install 06:** qbittorrent, prowlarr and flaresolverr healthy; 13/13 app checks pass.
- **#26 and #27:** CI 5/5 on both. Fresh Podman containers: each step ran twice and the second run changed nothing; `ci-check-seerr` 14/14.
- **#28:**
  - Vitest 217/217; Python 195 OK; smoke 170/170.
  - CI 5/5 on `64e3b3b`. The core job's hub → real Seerr request passed, and the request was seen in Seerr.
  - Locally, against a real Seerr v3.5.2 and Jellyfin 10.11.11 in Podman: an admin's request was approved; kid was imported (permissions 32) and their request waited; a repeat was refused.
  - Screenshots in the Clarence theme at 1280 and 390 px, looked at.
  - `/code-review`: 5 findings, all fixed in `64e3b3b`: the outcome on the search page, fixed words instead of `why` from the URL, no fallback to another Seerr user, failed requests free their seasons, Seerr's media list read page by page.
- **rc.7 image:** pulls anonymously (manifest 200).

**Not verified**
- rc.7 and Seerr on brook: they wait for the owner's install 06 steps 6 and 7.
- A real download end to end: needs indexers on brook.
- The Downloads view with a real Sonarr/Radarr queue entry: CI only checked that `/api/activity` reaches both apps with no problems.

**Owner decisions**
- "merge it and tag rc.4", "merged it and tag rc.5", "merge it and tag rc.6"; on the dock: "There is a bar below the navigation, which should be the dock... currently not the dock" (→ #25); then "Dock is now fixed".
- "Do the home view after downloads" (T-035).
- On T-025's four open decisions, "B, A, A, b": D-027 B, D-028 A, D-029 A, D-030 B.
- "go ahead with the Seerr part"; "merged it, proceed"; "merged it, tag rc.7".

### 2026-12-20 (evening): install 05 verified, D-026 reading, T-024 D panels PR #23 (fedora)

**Shipped**
- `6dc6193` handoff: #22 merged as `487fe5b`, series + movies verified on brook.
- `b4dcc23` docs: D-026 `reading` module (Kavita for manga, manhwa, comics and ebooks; Phase 2; no automatic downloads), T-034; architecture, scope and roadmap updated.
- PR #23 merged as `dd626c1` (head `29ff70a`, CI 5/5 green incl. core-up media checks against real Jellyfin/Sonarr/Radarr); tag `v0.1.0-rc.4`: hub media core (`hub/src/core/media.ts`, `hub/src/app/media.tsx`), `/api/library/[kind]`, `/api/search`, `/api/img/jellyfin/[id]`, `/details/[type]/[id]`; `PanelProps.media` + `Panel.wide`; series and movies hub parts; keys into the hub through `core/compose.yml`; fake Jellyfin also stands in for Sonarr/Radarr; install 05 step 5.

**Verified**
- On brook, read-only: 6 services healthy; Sonarr and Radarr root folders, Jellyfin connections and HD-1080p without Remux; Jellyfin libraries Shows `/data/media/tv` and Movies `/data/media/movies`. API shapes: Sonarr 4.0.20 lookup has `tmdbId`, and `term=tmdb:<id>` works; Radarr 7.0.3 `movie/lookup/tmdb` → 200; Jellyfin `/Items?userId=` → 200.
- Locally on #23: Vitest 199/199, typecheck clean, build clean, `ci-hub-smoke.sh` 131/131, Python 162 OK, `hub-registry --check` up to date, plugin proxy check passed.
- `/code-review medium`: 4 findings. Fixed: shows matched on the TVDB id as well; poster proxy answers 404 with no media module; key trust boundary written into the hub README. No change: `tmdb:` lookup (checked against real Sonarr on brook).

**Not verified**
- `ci-core-up.sh` media checks (Docker; CI only); CI on `29ff70a` was still running at handoff. The panels in a real browser on brook (needs rc.4).

**Owner decisions**
- Manga/manhwa: "The new module sounds interesting. Add it to the plan and proceed with your planned tasks". Taken as option A (Phase 2), as recommended → D-026.
- Anime: confirmed it was already planned (T-026, after downloads).

## Archive
- [2026-12-20 T-024 C movies/Radarr](../docs/session-notes/2026-12-20-t024-movies.md)
- [2026-12-20 T-024 A setup steps, B series](../docs/session-notes/2026-12-20-t024-setup-series.md)
- [2026-12-19/20 T-023 hub look, themes, rc.3](../docs/session-notes/2026-12-20-hub-themes-rc3.md)
- [2026-12-19 T-033 Kuma ready](../docs/session-notes/2026-12-19-kuma-ready.md)
- [2026-12-19 public image, hub sign-in](../docs/session-notes/2026-12-19-public-image-hub-signin.md)
- [2026-12-17 storage, no-terminal requirement](../docs/session-notes/2026-12-17-storage-no-terminal.md)
- [2026-12-17 hub proxy, Phase 1 plan](../docs/session-notes/2026-12-17-hub-proxy-phase1.md)
- [2026-12-17 plugin installs](../docs/session-notes/2026-12-17-plugin-installs.md)
- [2026-12-16 corner CLI](../docs/session-notes/2026-12-16-corner-cli.md)
- [2026-12-16 brook install](../docs/session-notes/2026-12-16-brook-install.md)
- [2026-12-13 bootstrap](../docs/session-notes/2026-12-13-bootstrap.md)
