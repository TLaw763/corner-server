# Tracker

Every work item lives here. The handoff points to items by ID and doesn't repeat them.

## How to use

- **ID:** `T-NNN`, never reused.
- **Type:** `feat` · `fix` · `spike` (research or prototype) · `docs` · `build` · `test` · `chore` · `decision` (an item whose output is a register entry).
- **Priority:** `P0` (blocks everything) · `P1` (this phase) · `P2` (next) · `P3` (someday).
- **Status:** `todo` · `in progress` · `blocked` (say on what) · `review` (PR open) · `owner-test` (waiting for the owner to check it) · `done`.
- **Who:** `AI` (the assistant can do it alone) · `Owner` (needs the owner: a decision, a manual check, accounts, money) · `Both`.
- **Link:** PR, D-number, or phase doc.
- When an item is done, move it to **Done** with the date and the merged PR or SHA.
- New ideas go in **Inbox / ideas** until they're triaged into a priority. Triaging is quick; ask the owner during `/whats-next` if it's unclear.

## Active

| ID | Item | Type | Pri | Status | Who | Link | Notes |
|---|---|---|---|---|---|---|---|
| T-006 | Release workflow: build hub image to private GHCR on tag | build | P1 | done | Both | D-002, [releases](process/releases.md) | test tag v0.1.0-rc.1 released 2026-12-17 (run 50102519044): ghcr.io/tlaw763/corner-hub:0.1.0-rc.1 pushed, pulled back and ran |
| T-012 | Run `core/host/network-to-nm.sh` on brook (Wi-Fi → NetworkManager), then plug in Ethernet | chore | P2 | blocked | Owner | [install 02 §3](install/02-host.md) | 2026-12-16 owner: "hold off on 1 until i get a cable" — waits for a network cable |
| T-021 | Storage on brook (D-020: system disk): media folder tree per module, `corner doctor` storage checks, Samba share of the media folder | feat | P1 | done | owner | [plan](phases/T-021-storage-plan.md), PR #9 | slice 2; merged 2026-12-17 as 8e71f91 (CI core job 27/27); owner: install 04 on brook after install 03 (checklist in PR #9); 2026-12-19 on brook: `corner doctor` all good, Samba share `media` up (anonymous refused), owner wrote a folder over SMB as enigmic |
| T-029 | Two-tier pool (mergerfs), nightly mover, add-a-drive (from Clarence, inventory §2) | feat | P3 | blocked | AI | D-020 | waits for a second drive in brook (owner will say) |
| T-030 | No-terminal path for Clarence's owner (D-009): root steps (D-018) and GHCR access (D-021) without a terminal; audit setup/update/module flows | chore | P1 | done | AI | D-009, D-018, D-021 | must be settled before Phase 2; raised 2026-12-17; plan [T-030](phases/T-030-no-terminal-plan.md) drafted 2026-12-19, D-022 A accepted 2026-12-19; done 2026-12-19 |
| T-020 | Core services + `corner up/down/status` (+ T-017): merged 2026-12-17 `1005cdf`; owner runs `docs/install/03-core.md` on brook | feat | P1 | done | Owner | PR #8 | results go in PR #8 and the handoff; 2026-12-19 on brook: `corner up` done, all four core services healthy (hub rc.2) |
| T-022 | Hub login with Jellyfin, sessions, SQLite with numbered migrations | feat | P1 | done | AI | [Phase 1 plan](phases/01-core-media-plan.md) | slice 3; owner said yes 2026-12-19, plan [T-022](phases/T-022-hub-login-plan.md) approved 2026-12-19, branch feat/T-022-hub-login; merged 2026-12-19 as 412da24 (PR #11), released in v0.1.0-rc.2 (run 50476334547 green); owner checklist in PR #11; 2026-12-19 owner signed in to the hub on brook ("signed in to the hub") |
| T-031 | Gate plugin pages and APIs by session: a per-frame token the hub gives each panel, since sandboxed frames can't send the hub's cookie, and a way for plugins to verify the X-Corner-* headers (T-022 as built) | feat | P2 | planned | AI | D-019, [T-022 plan](phases/T-022-hub-login-plan.md) | before any plugin shows per-user or private data |
| T-032 | Re-check hub sessions against Jellyfin (user deleted, disabled, admin removed) with a Jellyfin API key | feat | P2 | planned | AI | [T-022 plan](phases/T-022-hub-login-plan.md) | after T-024 sets up a Jellyfin API key; until then documented in install 03. Also gates `/admin` and its link (admin rights are read at sign-in; review of #15) |
| T-033 | Uptime Kuma ready without its setup screens: SQLite by env, admin made by `corner up`, `corner logins`; first `[[setup]]` runner | feat | P1 | done | AI | [T-033 plan](phases/T-033-kuma-ready-plan.md), PR #12, PR #13 | owner asked 2026-12-19 (no technical setup); merged 2026-12-19 as 8b4a9be + 8500260 (password hidden unless `logins show kuma`); on brook: `corner up` healthy, owner's `logins --check` → login works |
| T-023 | Hub layout (top bar + dock), themes (D-023: "corner" default, Clarence as an option, create/import/export), plugin theme.css, `/admin` | feat | P1 | done | AI | [T-023 plan](phases/T-023-hub-themes-plan.md), D-023 | slice 4; plan approved 2026-12-19; 4 PRs: layout + engine (#14 merged 818e116), admin (#15 merged ef9a862), themes in admin (#16 merged 1700ad4), Clarence theme (#17 merged 4b53a3a); v0.1.0-rc.3 on brook 2026-12-20, Clarence active; review follow-ups #18 merged f735ef8 |
| T-024 | `series` + `movies` modules (Sonarr/Radarr, setup steps, panels) | feat | P1 | done | AI | [T-024 plan](phases/T-024-series-movies-plan.md), D-024, D-025 | slice 5; plan approved 2026-12-20; A merged #19 `ad374b9` + #20 `41f5fdc`; B series merged #21 `552301b`; C movies merged #22 `487fe5b`; both modules on brook, verified 2026-12-20 (install 05); D hub panels merged #23 `dd626c1`; tag `v0.1.0-rc.4`; rc.4 on brook verified 2026-12-20; layout fix #24 `bce839f`; dock like Clarence's #25 `8bddbff`, tag `v0.1.0-rc.6`; rc.6 on brook 2026-12-20, hub healthy, keys set; owner: "Dock is now fixed" (search used on brook; the #23–#25 checklists weren't reported item by item) |
| T-025 | `downloads` module (qBittorrent, Prowlarr, FlareSolverr, Seerr, requests, activity) | feat | P1 | done | AI | [T-025 plan](phases/T-025-downloads-plan.md) | slice 6; plan approved 2026-12-20 with D-027 B, D-028 A, D-029 A, D-030 B; A merged #26 `de00ff3` (on brook); B (Seerr) merged #27 `e387a03`; C (hub requests, Downloads view) merged #28 `a0ab8ab`, tag `v0.1.0-rc.7` (release run 50665797187 green, image public); 2026-12-20 on brook: install 06 steps 6–7 done (hub rc.7, Seerr ready, key present); Clarence's public indexers in brook's site.toml (6 added, 1337x timed out); #28 checklist: film and seasons requests pass and both are downloading; Downloads view at desktop and phone: owner "looks fine on desktop and phone"; done 2026-12-20 (owner: "mark T-025 done"); step 3, a non-admin's request waits, is left for when a non-admin Jellyfin user exists on brook (CI and the local Podman run covered it) |
| T-035 | Home dock item + home view (Clarence's: continue watching, next up, recently added) | feat | P1 | owner-test | AI | [T-035 plan](phases/T-035-home-plan.md), D-031 | owner 2026-12-20: "Do the home view after downloads"; after T-025, before T-026; plan approved 2026-12-20 (D-031 A); #29 merged `f48b844` 2026-12-20 (owner: "merge it and tag rc.8"), tag `v0.1.0-rc.8`, release run 50672782472 green, image public; rc.8 on brook 2026-12-20 (hub healthy; real Seerr honours `requestedBy`: the owner's 2 requests listed, an unknown user gets none); next: #29's 5-step checklist |
| T-036 | Indexer picker in the hub: Prowlarr's public sites as checkboxes, corner adds the ticked ones (no terminal, no list in the repo) | feat | P1 | planned | AI | D-027 | owner 2026-12-20: "Add Clarence's indexers to brook now, and do the hub checkboxes later"; before Clarence moves over (D-009); also show requests still searching on the Downloads view |
| T-037 | First downloads must show in Jellyfin, with details: libraries made by corner, Jellyfin's wizard state, container DNS | fix | P1 | todo | AI | T-024, T-025 | found 2026-12-20 on brook, three causes: (1) `modules/movies` and `modules/series` setup steps create libraries with only `PathInfos`, so `EnableInternetProviders` and `EnableRealtimeMonitor` default to false; (2) brook's Jellyfin wizard was never finished (`StartupWizardCompleted: false`): metadata refreshes were queued but never ran, and the setup pages were open without sign-in; (3) Jellyfin and Homepage were created before brook's `/etc/resolv.conf` changed (2026-12-19 13:04) and couldn't resolve any name. Fixed by hand on brook (owner's go): manual library scan, containers recreated, both options on, owner finished the wizard; then Your Name. (TMDB 372058) and Ted Lasso (97546) matched. Code fix to do: setup steps set both options (and correct existing libraries); `corner up`/`corner doctor` refuse or warn on an unfinished Jellyfin wizard and on containers that can't resolve names; a fresh-container CI check that a first file shows up with its TMDB id |
| T-026 | `anime` module | feat | P1 | owner-test | AI | [Phase 1 plan](phases/01-core-media-plan.md), [install 07](install/07-anime.md) | slice 7, first half (`jellyfin-theme` split off as T-038); owner 2026-12-21: "on the brook server there is no anime category, can you get that in along with the indexers"; 4 anime indexers added on brook 2026-12-21 (site.toml, no code); #30 merged `059481d`, tag `v0.1.0-rc.9`, release run 50872675861 green, image public; on brook 2026-12-21 with `audio = "japanese"`; "Scooped Up by an S-Rank Adventurer!" moved to `anime/` (12 episodes, English dubs, in Jellyfin's Anime library); Seerr update bug found there, fixed in #31 `ac7850a`, confirmed on brook |
| T-038 | `jellyfin-theme` module | feat | P2 | planned | AI | [Phase 1 plan](phases/01-core-media-plan.md) | split from T-026 on 2026-12-21 |
| T-039 | Anime audio per show in the hub (original / dub / both on the request and details page) | feat | P1 | owner-test | AI | [anime README](../modules/anime/README.md) | owner 2026-12-21: "I would like to original to be prefered, with english subs, but I would like to have the option to download the english dubs, as well", then "yes, build the audio choice into the hub"; checked against real Seerr v3.5.2 and Sonarr in Podman; #32 merged `9520ff3`, tag `v0.1.0-rc.10`, release run 50876859103 green, image public; on brook 2026-12-21, `corner up` without problems; waiting for the owner's look |
| T-027 | `corner update/rollback/backup`, host bridge, Update button | feat | P1 | planned | AI | D-013, D-018 | slice 8 |
| T-028 | Install from blank Debian runbook + Phase 1 gate (week of use, update, rollback) | chore | P1 | planned | Both | [roadmap](roadmap.md) | slice 9 |
| T-034 | `reading` module: Kavita for manga, manhwa, comics and ebooks; set up by `corner up`; Reading panel; files via the `media` share | feat | P2 | planned | AI | D-026, [roadmap](roadmap.md) Phase 2 | owner asked 2026-12-20; plan it (Kavita vs Komga, version, image size on brook) before building |
| T-018 | GitHub Actions off Node 20 (checkout, setup-python, setup-node) | build | P3 | planned | AI | | small follow-up, any time |

## Inbox / ideas

| ID | Idea | Raised (date, by) | Notes |
|---|---|---|---|

## Done

| ID | Item | Done (date) | PR / SHA |
|---|---|---|---|
| T-002 | Clarence feature inventory → `docs/inventory.md` (from media-imac `ede9bfc`); owner reviewed: "inventory OK" | 2026-12-17 | main |
| T-015 | Installable service modules (D-019): `corner module install` (PR A #6, `0a7cbb5`) + hub proxy `/m/<id>/…`, `/api/m/<id>/…`, sandboxed panel frames, `/api/theme.css` (PR B #7). Owner check on brook after Phase 1 (checklist in PR #7) | 2026-12-17 | #6 `0a7cbb5`, #7 `4650c50` |
| T-016 | iMac screen blank after 60 s (as on Clarence); run on brook by the owner, `consoleblank` = 60 checked 2026-12-16; owner confirmed 2026-12-17 the backlight goes fully dark | 2026-12-16 | PR #3, 323accb |
| T-005 | Hub shell: reads `hub.json`, module panels + `/api/m/<module>`, health; npm workspace; `corner hub-registry`; CI build + smoke test | 2026-12-16 | PR #4, db2f76a |
| T-004 | `corner` CLI: check, render, modules; example sites; 41 unit tests; CI renders + `docker compose config` | 2026-12-16 | PR #2, 50f2fec |
| T-003 | Module contract: `module.toml` (ADR-0003 Accepted) | 2026-12-16 | main |
| T-009 | Storefront design (ADR-0003 §4 Accepted) | 2026-12-16 | main |
| T-010 | Setup wizard design (ADR-0003 §2-3 Accepted, root steps D-018) | 2026-12-16 | main |
| T-007 | Owner's Debian iMac chosen and installed: brook (i3 iMac11,2), Debian 13 | 2026-12-16 | cbff7ac |
| T-011 | Host setup on brook: setup.sh all steps + hardware/imac power-on service (verified 2026-12-16) | 2026-12-16 | PR #1, 331a751 |
| T-008 | Kit rules R-001 to R-003 confirmed | 2026-12-13 | main |
| T-001 | Bootstrap: scope, starter decisions D-001 to D-014, architecture, roadmap | 2026-12-13 | main |
