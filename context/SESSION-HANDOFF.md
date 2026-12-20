# Session handoff

**Last updated:** 2026-12-20 · **Latest session:** 2026-12-20 T-024 C movies/Radarr (PR #22 open) (fedora)

> Rules for this file (assistant):
> - **First thing next session** always holds concrete, ordered steps (file, command, decision), never "continue the work".
> - Session blocks go newest first. Keep only the latest **two** here; move older ones to `docs/session-notes/YYYY-MM-DD-<topic>.md` and add a link under **Archive**.
> - Use absolute dates, PR numbers and commit SHAs. Record the owner's decisions in their own words (short quotes) *and* in the decision register.
> - Mark each item as **verified**, **not verified (why)** or **not done**.

## First thing next session

1. **Dock like Clarence's, PR #25 (`fix/T-024-bottom-dock`, CI 5/5 green, review clean):** rc.5 is on brook (verified: `corner-hub:0.1.0-rc.5` healthy), but the owner said the bar under the top bar "should be the dock". #25 makes it Clarence's: a glass bar fixed to the bottom, icon over label, accent line on the current item; module `icon`; phone top bar wraps. Seen in screenshots (Clarence theme, 1280 and 390 px). Next: owner merges (`gh pr merge 25 --squash --delete-branch -R TLaw763/corner-server`), tag `v0.1.0-rc.6` (owner OK), owner sets `hub_tag = "0.1.0-rc.6"` + `corner up`, browser checklists #23–#25, then T-024 → done. Open question for the owner: Clarence's **Home** item and home view (continue watching, recently added) as its own slice, before or after T-025?
2. **Owner decisions:** "merge it and tag rc.4"; "merged it and tag rc.5" (2026-12-20); then "There is a bar below the navigation, which should be the dock... currently not the dock. Gemini built this without any issues." → #25. Asked whether "add to queue" comes later: yes, Seerr requests in T-025 (D-025).
3. **Next slice: T-025 `downloads`** (qBittorrent, Prowlarr, FlareSolverr, Seerr). It needs a slice plan in `docs/phases/` and the owner's OK first. Anime (T-026) follows it.
4. **Kuma password (owner, still open):** change it in Kuma, then `ssh -t brook .local/bin/corner logins set kuma`, then `ssh brook .local/bin/corner logins kuma --check`.
5. Still open: PR #11 sign-in checklist; theme editor + live mood switch in a real browser; T-018 any time; T-012 / T-029 when hardware allows; T-034 `reading` (Phase 2, D-026).

## Sessions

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

### 2026-12-20 (later): T-024 B merged, C movies/Radarr PR #22 (fedora)

**Shipped**
- #21 merged `552301b` (series/Sonarr).
- PR #22 `feat/T-024-movies` (**open**): `modules/movies` (Radarr `7.0.3.10918-ls331`, the `latest` image's label on 2026-12-20; port 7878; generated key), steps `radarr` (root `/data/media/movies`, x264 +100, and Remux turned off in the same first pass, since Radarr's stock HD-1080p allows Remux-1080p) and `jellyfin` (Movies library, connection with `onMovie*` delete events; Radarr has no `onImportComplete`). `scripts/ci-check-series.py` → `scripts/ci-check-arr.py series|movies`; CI core job turns movies on; install 05 covers both.

**Verified**
- CLI unit tests 162/162; CI 5/5 green on #22 (core job: all Radarr/Movies checks ok, no FAIL); `/code-review medium`: no findings.
- Podman, real Radarr 7.0.3 + Jellyfin 10.11.11: first run sets all, second changes nothing; Remux turned back on and score +20 by hand are kept; a new Jellyfin key rewrites the connection once; wrong Radarr key fails in 0.075 s. Containers, network and folders removed.

**Not verified**
- Real `corner up` with series + movies on brook (owner, First thing step 2).

**Owner decisions**
- "merged #21, start on the movies module".
- Assistant choice (owner can amend): x264 +100 in Radarr too (the approved plan; Clarence only had it as an optional idea, media-imac docs/11 §11.6).

## Archive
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
