# Session handoff

**Last updated:** 2026-12-21 · **Latest session:** 2026-12-21 anime on brook (rc.9), audio choice in the hub (fedora)

> Rules for this file (assistant):
> - **First thing next session** always holds concrete, ordered steps (file, command, decision), never "continue the work".
> - Session blocks go newest first. Keep only the latest **two** here; move older ones to `docs/session-notes/YYYY-MM-DD-<topic>.md` and add a link under **Archive**.
> - Use absolute dates, PR numbers and commit SHAs. Record the owner's decisions in their own words (short quotes) *and* in the decision register.
> - Mark each item as **verified**, **not verified (why)** or **not done**.

## First thing next session

0. **T-042 backups**: plan approved 2026-12-24, being built on `feat/T-042-backup`. [T-034 reading](../docs/phases/T-034-reading-plan.md) (Phase 2) still needs the owner's OK before it's built.
0. **Owner: try the audio choice on brook** (rc.10): request an anime with Original or English dub; on "Scooped Up…", **Change audio** is there. Record on T-039 and T-026.
1. **Owner: PR #29's 5-step checklist on brook** (rc.8 is on brook since 2026-12-20, hub healthy): Home opens in the middle of the dock; Continue watching with Resume; Next up; Recently added, Downloading now, Your requests; phone width. Record results on T-035; it's then done.
2. **1337x** still times out through FlareSolverr (2026-12-20, twice); `corner up` retries. If it keeps failing, drop it from `cloudflare_indexers` (EZTV now reaches Sonarr: verified).
3. **T-037 (P1): first downloads in Jellyfin.** Three causes found and fixed by hand on brook 2026-12-20 (see the tracker row and `context/gotchas.md`): library options off, Jellyfin wizard unfinished, stale container DNS. Code fix next: slice plan, reproduce each on a fresh Jellyfin 10.11.11 in Podman, fix the movies/series setup steps and add `corner up`/`corner doctor` checks, plus a CI check.
4. **T-036, indexer picker in the hub** (owner: "do the hub checkboxes later"): slice plan first. Also show requests still searching on the Downloads view.
5. **Then T-038** (`jellyfin-theme`); "New for you" on Home is a later item (left out of D-031).
6. **Kuma password (owner, still open):** change it in Kuma, then run `ssh -t brook .local/bin/corner logins set kuma`, then `ssh brook .local/bin/corner logins kuma --check`.
7. **Still open:**
   - PR #11 sign-in checklist;
   - theme editor and live mood switch in a real browser;
   - T-018, any time;
   - T-012 / T-029, when hardware allows;
   - T-034 `reading` (Phase 2, D-026).

## Sessions

### 2026-12-21: anime on brook, rc.9, audio choice in the hub (fedora)

**Shipped**
- 4 anime indexers in brook's `site.toml`; T-026 #30 merged `059481d`; `v0.1.0-rc.9` released and on brook with `[modules.anime] audio = "japanese"`. Previous code on brook: `~/corner-server.rc8`; previous config: `/srv/corner/site.toml.bak-rc8`.
- "Scooped Up by an S-Rank Adventurer!" moved to `anime/` through Sonarr (hard links kept). Its 12 files are English dubs; its profile was left on HD-1080p.
- `downloads/seerr` failed on brook when updating Seerr's existing Sonarr server: fixed in #31; `corner up` on rc.10 finishes without problems.
- T-039 #32 merged `9520ff3`, #31 merged `ac7850a`; `v0.1.0-rc.10` released and on brook (previous code `~/corner-server.rc9`, config `site.toml.bak-rc9`): audio choice on the request form, and **Change audio** on a show's page for admins.

**Verified**
- brook: 10 services healthy, 12 anime episodes in Jellyfin's Anime library, Seerr's anime target is `Anime - Japanese`.
- T-039: real Seerr v3.5.2, Sonarr and Jellyfin in Podman with the built hub: a non-admin's choice waits with its profile, and after approval Sonarr has the show on it; an admin's change reaches Sonarr.

**Not verified**
- T-039's pages on brook while signed in (owner); a real anime download from start to finish.

**Owner decisions**
- "merged it, tag rc.9 and put it on brook"; "I would like to original to be prefered, with english subs, but I would like to have the option to download the english dubs, as well"; "Move the anime to the anime category"; "yes, build the audio choice into the hub"; "merged both, tag rc.10 and put it on brook".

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

## Archive
- [2026-12-20 downloads A, B, C, rc.7](../docs/session-notes/2026-12-20-downloads-rc7.md)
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
