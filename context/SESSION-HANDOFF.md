# Session handoff

**Last updated:** 2026-12-20 · **Latest session:** 2026-12-20 T-024 C movies/Radarr (PR #22 open) (fedora)

> Rules for this file (assistant):
> - **First thing next session** always holds concrete, ordered steps (file, command, decision), never "continue the work".
> - Session blocks go newest first. Keep only the latest **two** here; move older ones to `docs/session-notes/YYYY-MM-DD-<topic>.md` and add a link under **Archive**.
> - Use absolute dates, PR numbers and commit SHAs. Record the owner's decisions in their own words (short quotes) *and* in the decision register.
> - Mark each item as **verified**, **not verified (why)** or **not done**.

## First thing next session

1. **PR #22 (movies/Radarr, T-024 C):** CI 5/5 green on the branch head, `/code-review medium` found nothing. If the owner hasn't merged: `gh pr merge 22 --squash --delete-branch -R TLaw763/corner-server`. Check with `gh pr view 22`, then record the merged SHA in `docs/tracker.md` (T-024).
2. **Owner on brook after #22 (install 05, `docs/install/05-series-movies.md`, now both modules):** copy files, `ssh -t brook .local/bin/corner logins set jellyfin` (once), add `[modules.series]` and `[modules.movies]` to `/srv/corner/site.toml` (the two `printf` lines), `ssh brook .local/bin/corner up`. Expect the four `setup series/…` and `setup movies/…` lines in the doc; Radarr at `http://brook.local:7878`, HD-1080p without Remux. Record the result.
3. **T-024 D: hub panels** (plan `docs/phases/T-024-series-movies-plan.md` PR D; D-025: no Add button): library panel per module from Jellyfin, `/api/search` over Sonarr + Radarr lookups, `/details/[type]/[id]`, posters through `/api/img/jellyfin/[id]`; extend `scripts/fake-jellyfin.py` with fake Sonarr/Radarr. Keys from the hub's env, never hub.json. Needs a new hub rc tag for brook afterwards (owner OK).
4. **Kuma password (owner, still open):** change it in Kuma, then `ssh -t brook .local/bin/corner logins set kuma`, then `ssh brook .local/bin/corner logins kuma --check`.
5. Still open: PR #11 sign-in checklist; theme editor + live mood switch in a real browser; T-018 any time; T-012 / T-029 when hardware allows.

## Sessions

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

### 2026-12-20: T-024 A setup steps + Jellyfin key, B series/Sonarr (fedora)

**Shipped**
- PR #19 `ad374b9` (T-024 A): `corner up` runs modules' `[[setup]]` steps after health (`cli/corner/setup.py`, helpers `cli/corner/setupkit.py`; exit 0 done / 2 skipped / else failed; root steps never run, D-022); secret settings with `generate = "token"` made once into `.env` (`cli/corner/envfile.py`); `corner logins set jellyfin` makes or reuses a Jellyfin API key "corner" and keeps only the key (D-024, `cli/corner/jellyfin.py`).
- PR #20 `41f5fdc`: review fixes for #19 (merged before they reached it): a step sees only its own module's secrets + the Jellyfin key; interactive steps run on the terminal (skipped without one); output in order; `read_env` undoes render's escaping; plain `corner logins` doesn't fail without a Jellyfin key, plain `show` = Kuma.
- PR #21 `feat/T-024-series` (**open**, head `3db4520`): `modules/series` (Sonarr `4.0.20.3014-ls10`, generated key, sign-in only from outside the home network), steps `sonarr` (root `/data/media/tv`, format x264 +100 on HD-1080p/720p, no Remux) and `jellyfin` (Shows library, Sonarr→Jellyfin connection); one-line step errors; install 05; CI core job turns series on and checks it via `scripts/ci-check-series.py`.

**Verified**
- CLI unit tests 158/158; CI 5/5 green on #19, #20, #21 (#21's core job: 256 ok lines, no FAIL, series checks against real Sonarr + Jellyfin).
- Podman, real Jellyfin 10.11.11: key made, reused, wrong password refused, made-up key rejected. Real Sonarr 4.0.20 + Jellyfin on one network: first run sets everything, second changes nothing, replaced Jellyfin key rewritten once, owner's own "My Emby" connection and hand-tuned score (+20) left alone, wrong Sonarr key fails in 0.07 s, unwritable folder gives one line. All test containers, network and keys removed.
- `/code-review medium` on #19 (5 findings → #20) and #21 (4 fixed in `3db4520`, 1 no change: CI shows keyless API calls get 401).

**Not verified**
- Real `corner up` with series on brook (owner, First thing step 2). `corner logins set jellyfin` typed interactively (CI calls the same function directly).

**Owner decisions**
- "Start the plan" (T-024, D-024/D-025 as recommended); "merged, start on the series module".
- Assistant choices (recorded here, owner can amend): Sonarr's stable 4.x, not the 5.0 dev tags; sign-in `Forms` + `DisabledForLocalAddresses`; media folder mounted whole at `/data/media` in Sonarr (same path as Jellyfin, hardlinks later).

**Notes**
- New gotchas in `context/gotchas.md`: lscr dev tags, rootless Podman PUID/`:Z`, Sonarr hides saved keys, `forceSave` doesn't skip the connection test.

## Archive
- [2026-12-19/20 T-023 hub look, themes, rc.3](../docs/session-notes/2026-12-20-hub-themes-rc3.md)
- [2026-12-19 T-033 Kuma ready](../docs/session-notes/2026-12-19-kuma-ready.md)
- [2026-12-19 public image, hub sign-in](../docs/session-notes/2026-12-19-public-image-hub-signin.md)
- [2026-12-17 storage, no-terminal requirement](../docs/session-notes/2026-12-17-storage-no-terminal.md)
- [2026-12-17 hub proxy, Phase 1 plan](../docs/session-notes/2026-12-17-hub-proxy-phase1.md)
- [2026-12-17 plugin installs](../docs/session-notes/2026-12-17-plugin-installs.md)
- [2026-12-16 corner CLI](../docs/session-notes/2026-12-16-corner-cli.md)
- [2026-12-16 brook install](../docs/session-notes/2026-12-16-brook-install.md)
- [2026-12-13 bootstrap](../docs/session-notes/2026-12-13-bootstrap.md)
