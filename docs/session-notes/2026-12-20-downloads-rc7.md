# 2026-12-20 (night): downloads A, B, C and rc.7

Moved from `context/SESSION-HANDOFF.md`; links are relative to that file.

### 2026-12-20 (night): T-024 dock fixes, T-025 downloads A, B, C, hub rc.7 (fedora)

**Shipped**
- **T-024 follow-ups:**
  - #24 `bce839f`: footer in the shell's last row, dock on details pages; tag `v0.1.0-rc.5`.
  - #25 `8bddbff`: dock like Clarence's, a fixed glass bar at the bottom with icons; tag `v0.1.0-rc.6`. On brook, verified.
- **T-025 plan:** `2724492` (`docs/archive/T-025-downloads-plan.md`); decisions D-027 to D-030 in `0913c5c`.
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
