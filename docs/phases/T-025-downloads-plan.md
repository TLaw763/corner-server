# Slice plan: T-025 `downloads` module (Phase 1, slice 6)

- **Tracker item / phase:** T-025 · Phase 1
- **Decisions it depends on:** D-010 (port from Clarence, keep its paths), D-019, D-020/T-021 (media on one disk, hardlinks), D-022 (no root), D-024 (Jellyfin key), D-025 (adding goes through Seerr). **D-027 B, D-028 A, D-029 A, D-030 B** (owner, 2026-12-20: "B, A, A, b").
- **Approved:** 2026-12-20, with the owner's choices above (D-027 and D-030 differ from the recommendations).
- **Branches:** `feat/T-025-downloads` (A), `feat/T-025-seerr` (B), `feat/T-025-requests` (C)
- **Reference:** Clarence's live settings, `media-imac/docs/11-downloads-spec.md` (2026-12-10). Used as a feature reference only; nothing is copied.

## Behaviour
- **Before:** Sonarr and Radarr are set up but can't fetch anything; the hub searches and shows the library, with no way to add (D-025).
- **After:** turning on `downloads` in `site.toml` and running `corner up` starts qBittorrent, Prowlarr, FlareSolverr and Seerr, already wired together. In the hub, a search result or details page has **Request**; the item shows **Requested → Downloading (with %) → Available**, and lands in Jellyfin by itself. A **Downloads** dock item shows what's downloading now. Clarence's pipeline, with no clicking in the apps' own screens: public indexers come from the install's `site.toml` (D-027).

## How it fits together
```
hub Request ──► Seerr (as the signed-in person) ──► Sonarr / Radarr ──► Prowlarr ──► indexers (from site.toml, D-027)
                                                        │                  └─ FlareSolverr (Cloudflare)
                                                        ▼
                                                  qBittorrent → <media>/downloads/<tv|movies>
                                                        │ done
                                                        ▼
                                  hardlink into <media>/tv | movies → Jellyfin refresh (T-024)
```
Every container that touches files mounts the media folder at `/data/media`, as Sonarr and Radarr already do, so imports are hardlinks, not copies.

## PR A: `downloads` module: qBittorrent, Prowlarr, FlareSolverr
| Area | Files | What changes |
|---|---|---|
| module | `modules/downloads/` (`module.toml`, compose, README) | linuxserver qBittorrent, Prowlarr, FlareSolverr, pinned. Needs `series` or `movies` (one of, ADR-0003 `provides`). Folders `downloads/tv`, `downloads/movies`. Settings: ports (qBit UI 8080, peers 6881, Prowlarr 9696), seeding limits and queue sizes (Clarence's as defaults: ratio 2.0 / 7 days / 24 h idle, action Stop; 3 downloads, 7 uploads, 10 active). `indexers` (a list of Prowlarr's names for public sites, empty by default) and `cloudflare_indexers` (those of them that go through FlareSolverr). Generated secrets: Prowlarr API key, qBittorrent password. |
| qBittorrent first start | a `[[setup]]` step | qBittorrent's image makes a random password on first start and only logs it. corner writes its own generated password (as a PBKDF2 hash, the form qBittorrent keeps) into qBittorrent's config **before** the first start, so corner knows it without reading logs. Then by API: categories `tv`/`movies` → `/data/media/downloads/<cat>`, automatic torrent management on, no temp folder, seeding limits and queue from settings, UPnP off. |
| Prowlarr | a `[[setup]]` step | FlareSolverr as an indexer proxy for indexers tagged `flaresolverr`; Sonarr and Radarr as apps with **Full Sync**, so any indexer added in Prowlarr reaches them (TV 5000s, movies 2000s); minimum seeders 1. **Indexers from `site.toml`** (D-027): each name looked up in Prowlarr's own definitions and added with their defaults, tagged `flaresolverr` if listed so; added only, never deleted; an unknown name or one that needs a login stops the step with a plain message. Sign-in only from outside the home network, as Sonarr. |
| Sonarr/Radarr | a `[[setup]]` step | qBittorrent as download client (category `tv` / `movies`), completed download handling on, hardlinks on, remove completed downloads on (qBit stops at the seeding limit; the *arr removes it, so the library file stays). |
| CLI | `cli/corner/setup.py`, module contract | Today a step sees only its own module's secrets + the Jellyfin key (#20). `downloads` must also read Sonarr's and Radarr's keys. New: a step gets the secrets of the modules it lists in `[[setup]] uses = ["series", "movies"]`, and only if those are listed in the module's `requires`. Tests for both sides of that rule. |
| tests | `cli/tests/`, `scripts/ci-core-up.sh`, `scripts/ci-check-arr.py` | Unit: the `uses` rule, the indexer list (unknown name, needs-login, already there), the PBKDF2 config write (a known password checks against qBittorrent's format). CI core job: downloads on with series + movies; check qBit categories and limits, Prowlarr apps + proxy, an indexer added from the site's list (a test-only name, never a real site in the repo), the *arrs' download client, through their APIs; a second `corner up` changes nothing. Lesson: first-run steps tested against fresh containers. |
| docs | module README, `docs/install/06-downloads.md` | What it sets up, the `indexers` setting and indexers with logins in Prowlarr's page (D-027), the "network outage locks indexers out" note from Clarence. |

## PR B: Seerr (requests)
| Area | Files | What changes |
|---|---|---|
| module | `modules/downloads/` | Seerr service (pinned), port 5055, its own folder in `apps/downloads/seerr`. |
| first run (built 2026-12-20: Seerr takes its API key from `API_KEY`, so corner makes it like Sonarr's; the login step only makes the owner account) | `corner logins set seerr` (D-029) | Seerr's own first-run setup needs a Jellyfin **admin sign-in**; an API key isn't enough. Recommended: like D-024, `corner logins set seerr` asks once for a Jellyfin admin login, runs Seerr's setup with it (Jellyfin server `http://jellyfin:8096`, libraries Shows and Movies), keeps only Seerr's API key in `.env`, never the password. Until then the step says to run it. |
| setup | a `[[setup]]` step | Sonarr and Radarr servers in Seerr (`sonarr:8989`, `radarr:7878`, default, HD-1080p, roots `/data/media/tv` and `/data/media/movies`, season folders, monitor new seasons, search on add, movies minimum availability `released`); Jellyfin users imported; permissions per D-030 (admins auto-approve, others request and wait); partial (per-season) requests on. |
| tests | CI core job | Fresh Seerr + Jellyfin + Sonarr + Radarr: the login step, the servers and profiles through Seerr's API; a request for a known TMDB id reaches Radarr (added, monitored) without downloading anything (no indexers in CI). |
| docs | README, install 06 | Seerr's page at `:5055`; what the login step does. |

## PR C: Request and Downloads in the hub
| Area | Files | What changes |
|---|---|---|
| API | `/api/request` (Clarence's path) | `POST` from the hub's own pages (same-origin check): TMDB id, type, and for shows the seasons. Sent to Seerr **as the signed-in person** (`X-Api-User`, their Seerr user found by Jellyfin id; imported if new), so Seerr's own history and permissions apply. Seerr's key stays in the hub's env (`SEERR_API_KEY`), never `hub.json`. |
| status | `src/core/media.ts` | Each search result and details page gets a status: **Available**, **Partly available**, **Downloading** (with % from the Sonarr/Radarr queue), **Requested**, **Waiting for approval** (D-030), or nothing; from Seerr's media info by TMDB id, plus the *arr queue. |
| details | `/details/[type]/[id]` | **Request** button. Shows: a season list (all ticked; works without JavaScript, a plain form) and "Request all". After a request: the new status, no page full of errors if Seerr refuses (its message, in plain words). |
| search | series and movies panels | A **Request** button on cards that aren't there yet (movies: one click; shows: opens details to pick seasons). |
| Downloads | `modules/downloads/hub/index.tsx`, `/api/activity` | Dock item **Downloads** (icon: an arrow into a tray): what's downloading now (title, %, time left, from the Sonarr and Radarr queues and qBittorrent), and the last few that arrived. Read-only, no pause/delete here (those stay in qBittorrent's page). |
| tests | `media.test.ts`, smoke, fake | Fake Seerr and queue in `scripts/fake-jellyfin.py`; smoke: request a movie and a show (seasons), status changes, a refused request shows Seerr's reason, cross-site POST refused, no session → 401. **Screenshots** of details, search and Downloads at 1280 and 390 px with the Clarence theme before asking for review (lessons). |
| docs | hub README, module README | The request flow and paths. |
| release | tag `v0.1.0-rc.7` (owner OK) | |

**As built (2026-12-20):** the logic is in `src/core/requests.ts` (not `media.ts`). No separate "Request all" button: every open season is ticked, so **Request ticked seasons** asks for all of them unless some are unticked. Downloads reads Sonarr's and Radarr's queues, which carry qBittorrent's progress; the hub never talks to qBittorrent. If Seerr can't be asked, search cards show no statuses or buttons and the details page says what to run. Checked against a real Seerr v3.5.2 and Jellyfin 10.11.11 in Podman: an admin's request approved, a new user imported on their first request and left waiting, statuses and Seerr's refusal shown.

## Checks
- **Data:** new app folders under `/srv/corner/apps/downloads/`. Downloads land in `/srv/media/downloads/…` on the same disk as the libraries (hardlinks). Nothing existing is migrated.
- **Security:** qBittorrent's UI password, Prowlarr's and Seerr's API keys are generated or made once, kept only in `.env`. The hub gets only Seerr's key and the *arr keys it already has. Requests are POST-only from the hub's own origin, signed in, as that person in Seerr. qBittorrent's UI is password-protected even at home (it can delete files); Prowlarr and Seerr follow the Sonarr pattern (sign-in from outside the home network).
- **Network:** torrent peers on port 6881 tcp+udp from the home IP, no VPN (D-028). UPnP off; forwarding 6881 on the router is optional (faster, not needed).
- **Disk:** about 1.2 GB of images (FlareSolverr carries a browser, ~600 MB). brook has 438 GB free.
- **Clarence's owner (D-009):** everything is automatic except D-029's one login (and indexers' list, which is a setting); both come into the wizard in Phase 2.

## Risks
- **Seerr's setup API** isn't a documented contract; it can change between versions. Image pinned; CI runs the real image fresh every time; checked in a spike at the start of PR B. If it can't be automated reliably, fall back to D-029 B (owner clicks Seerr's wizard once).
- **qBittorrent's password format** (PBKDF2 in the config) could change; pinned, unit-tested, CI checks the login works.
- **Indexers fail** (Cloudflare, domains, network outages lock them out for hours, Clarence §10). The Downloads panel will say when Prowlarr has no working indexer, so "nothing downloads" has a visible reason.
- **Legal:** what's downloaded is the install owner's responsibility; the repo ships no indexer list, only the mechanism (D-027).

## Verification plan
- **Unit:** the `uses` secrets rule; PBKDF2 config; media status mapping; request validation.
- **CI:** fresh containers of every app, set up by `corner up`, checked by API; a second run changes nothing; a Seerr request reaches Radarr.
- **Owner on brook (after each PR):** install 06: turn on with your `indexers` list (D-027), `corner logins set seerr` (D-029), then in the hub request one show and one movie and watch them arrive in Jellyfin.

## Rollback
Turn `downloads` off in `site.toml` and `corner up`: its containers stop; Sonarr/Radarr keep a qBittorrent download client that can't be reached (harmless: they show a health warning; documented, removed by hand). Its folders stay in `/srv/corner/apps/downloads/` and `/srv/media/downloads/` until removed by hand. Revert a PR or stay on the previous hub tag.

## Out of scope
- Anime: its own category, client and Seerr anime profile (T-026, next-but-one).
- Home view (T-035, after this).
- Usenet, Bazarr subtitles, 4K, import lists (Clarence §11 recipes; ideas for later).
- Pausing or deleting downloads from the hub; per-person quotas.
- VPN (D-028 recommends later), games downloads (`games-search`, Phase 2).

## Decisions (settled 2026-12-20, owner: "B, A, A, b"; register D-027 to D-030)
- **D-027 B:** indexers listed in the install's `site.toml`, added by corner; nothing in the repo (recommended A).
- **D-028 A:** no VPN now.
- **D-029 A:** `corner logins set seerr`.
- **D-030 B:** admins auto-approved; others wait for approval (recommended A).
