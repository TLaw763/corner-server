# Session handoff

**Last updated:** 2026-12-20 · **Latest session:** 2026-12-20 (late) brook rc.7 + Seerr + indexers, T-025 done, T-035 Home, rc.8 (fedora)

> Rules for this file (assistant):
> - **First thing next session** always holds concrete, ordered steps (file, command, decision), never "continue the work".
> - Session blocks go newest first. Keep only the latest **two** here; move older ones to `docs/session-notes/YYYY-MM-DD-<topic>.md` and add a link under **Archive**.
> - Use absolute dates, PR numbers and commit SHAs. Record the owner's decisions in their own words (short quotes) *and* in the decision register.
> - Mark each item as **verified**, **not verified (why)** or **not done**.

## First thing next session

1. **Owner: PR #29's 5-step checklist on brook** (rc.8 is on brook since 2026-12-20, hub healthy): Home opens in the middle of the dock; Continue watching with Resume; Next up; Recently added, Downloading now, Your requests; phone width. Record results on T-035; it's then done.
2. **1337x** still times out through FlareSolverr (2026-12-20, twice); `corner up` retries. If it keeps failing, drop it from `cloudflare_indexers` (EZTV now reaches Sonarr: verified).
3. **T-037 (P1): first downloads in Jellyfin.** Three causes found and fixed by hand on brook 2026-12-20 (see the tracker row and `context/gotchas.md`): library options off, Jellyfin wizard unfinished, stale container DNS. Code fix next: slice plan, reproduce each on a fresh Jellyfin 10.11.11 in Podman, fix the movies/series setup steps and add `corner up`/`corner doctor` checks, plus a CI check.
4. **T-036, indexer picker in the hub** (owner: "do the hub checkboxes later"): slice plan first. Also show requests still searching on the Downloads view.
5. **Then T-026** (`anime` + `jellyfin-theme`); "New for you" on Home is a later item (left out of D-031).
6. **Kuma password (owner, still open):** change it in Kuma, then run `ssh -t brook .local/bin/corner logins set kuma`, then `ssh brook .local/bin/corner logins kuma --check`.
7. **Still open:**
   - PR #11 sign-in checklist;
   - theme editor and live mood switch in a real browser;
   - T-018, any time;
   - T-012 / T-029, when hardware allows;
   - T-034 `reading` (Phase 2, D-026).

## Sessions

### 2026-12-20 (late): brook on rc.7 + Seerr, Clarence's indexers, T-025 done, T-035 Home, rc.8 (fedora)

**Shipped**
- brook: install 06 steps 6–7 (Seerr ready, hub rc.7); Clarence's 7 public indexers in brook's `site.toml` (6 added; 1337x timed out). Old file: `/srv/corner/site.toml.bak-2026-12-20`.
- D-027 amended (hub checkbox picker later, T-036); D-031 accepted (Home: A).
- T-035 Home, #29 merged `f48b844`, tag `v0.1.0-rc.8`, release run 50672782472 green, image public (manifest 200); rc.8 on brook (owner: "yes, put rc.8 on brook and run corner up").
- brook read-only after rc.8: hub `corner-hub:0.1.0-rc.8` healthy; real Seerr's `GET /request?requestedBy=` lists the owner's 2 requests and none for an unknown user; EZTV reached Sonarr.

**Verified**
- brook (read-only): hub rc.7 healthy, `corner logins seerr --check` OK, `SEERR_API_KEY` present; both requests reached Radarr/Sonarr and download (Your Name. 1080p, Ted Lasso 22 episodes).
- #28 checklist on brook: steps 1, 2, 4 passed (owner: "Downloads view looks fine on desktop and phone"); T-025 done.
- #29: Vitest 237/237, Python 196 OK, smoke 182/182, plugin proxy OK, CI 5/5 on `d6325fb`; real Jellyfin 10.11.11 in Podman (Resume/NextUp/Latest shapes, built hub's Home filled); screenshots 1280/390 px in the clarence theme; `/code-review`: 5 findings, 4 fixed in `d6325fb` (movies-only Jellyfin errors, Seerr FAILED/COMPLETED, Downloading now problems, null panels only dropped on Home), 1 checked and unchanged (`requestedBy` is in Seerr v3.5.2's spec).

- brook fixes for T-037 (by hand, owner's go): manual library scan; Jellyfin and Homepage recreated (stale DNS); Movies/Shows `EnableInternetProviders` and `EnableRealtimeMonitor` on; owner finished Jellyfin's wizard. Verified: Your Name. TMDB 372058 and Ted Lasso TMDB 97546 with posters, 7 episodes named.

**Not verified**
- #29 checklist on brook (owner); #28 step 3 (no non-admin Jellyfin user on brook).

**Owner decisions**
- "yes, copy the files and run corner up"; "Add Clarence's indexers to brook now, and do the hub checkboxes later"; "yes, mark T-025 done and start the home view plan"; "approve the plan with downloads and requests on Home"; "merge it and tag rc.8"; "yes, put rc.8 on brook and run corner up"; "yes, run the library scan and add the tracker item"; "go ahead and recreate the stuff on brook"; "Yes, please proceed" (library options); Jellyfin wizard: "Done".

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

## Archive
- [2026-12-20 install 05, D-026 reading, T-024 D panels](../docs/session-notes/2026-12-20-install05-reading.md)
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
