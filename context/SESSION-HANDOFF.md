# Session handoff

**Last updated:** 2026-12-20 · **Latest session:** 2026-12-20 T-024 A (setup steps, Jellyfin key) + B (series/Sonarr, PR #21 open) (fedora)

> Rules for this file (assistant):
> - **First thing next session** always holds concrete, ordered steps (file, command, decision), never "continue the work".
> - Session blocks go newest first. Keep only the latest **two** here; move older ones to `docs/session-notes/YYYY-MM-DD-<topic>.md` and add a link under **Archive**.
> - Use absolute dates, PR numbers and commit SHAs. Record the owner's decisions in their own words (short quotes) *and* in the decision register.
> - Mark each item as **verified**, **not verified (why)** or **not done**.

## First thing next session

1. **PR #21 (series/Sonarr, T-024 B):** CI 5/5 green on `3db4520`, `/code-review` findings fixed. If the owner hasn't merged: `gh pr merge 21 --squash --delete-branch -R TLaw763/corner-server`. Check with `gh pr view 21`, then record the merged SHA in `docs/tracker.md` (T-024).
2. **Owner on brook after #21 (install 05, `docs/install/05-series-movies.md`):** copy files (`tar … | ssh brook …`), `ssh -t brook .local/bin/corner logins set jellyfin` (once), `ssh brook 'printf "\n[modules.series]\n" >> /srv/corner/site.toml'`, `ssh brook .local/bin/corner up`. Expect `setup series/sonarr: Sonarr ready…` and `setup series/jellyfin: Jellyfin: 'Shows' library…`; `http://brook.local:8989` opens with no sign-in. Record the result.
3. **T-024 C: `movies` module (Radarr)** on branch `feat/T-024-movies`, copying `modules/series` (folder `movies`, Movies library, `collectionType=movies`, Radarr notification fields `onMovieDelete`/`onMovieFileDelete…`; check them with `/api/v3/notification/schema` on a real Radarr in Podman first). Pin the current stable linuxserver/radarr tag: check the `latest` image's version label (the newest listed tags can be a dev branch with no image). Extend `scripts/ci-check-series.py` (or a sibling) and `ci-core-up.sh`. Then D (hub panels, D-025: no Add button).
4. **Kuma password (owner, still open):** change it in Kuma, then `ssh -t brook .local/bin/corner logins set kuma`, then `ssh brook .local/bin/corner logins kuma --check`.
5. Still open: PR #11 sign-in checklist; theme editor + live mood switch in a real browser; T-018 any time; T-012 / T-029 when hardware allows.

## Sessions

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

### 2026-12-19/20: T-023 hub look, admin, themes, Clarence; rc.3 on brook (fedora)

**Shipped**
- PR #14 (`818e116`, from the previous session): layout, theme engine, "corner" theme.
- PR #15 `ef9a862`: `/admin` (admins only): core version, hub image, site and host (`site.hostname` in hub.json from `corner render`), module states (built in / plugin / on / missing / off).
- PR #16 `1700ad4`: themes in admin: pick, Copy into an editor with live preview, import/export, delete; migration core/2 (`themes`, `settings`); admin API under `/api/admin`; `isForeign` shared with sign-out.
- PR #17 `4b53a3a`: Clarence theme: canyon backdrop as six still mood pictures (`hub/public/backdrops/canyon/`), mood by clock in Auto, glass blur; contrast tuned to pass AA over the whole picture. The build copies `public/` and `.next/static` into the standalone output (local previews never had the page CSS).
- PR #18 `f735ef8`: review follow-ups (custom rows shadowed by a built-in id; select lists use system colours).
- Tag `v0.1.0-rc.3` on `4b53a3a`; release run 50542873558 green.

**Verified**
- Each PR: hub unit tests (final 175/175), `ci-hub-smoke.sh` (final 96/96), `ci-plugin-proxy.sh` 42 ok, CI all green; Podman image build + `ci-image-check.sh` (backdrops ship in the image); `/code-review` on each PR, findings fixed (#16: 2, #17: 2 after merge → #18) or recorded (#15: T-032).
- brook (2026-12-20, after the owner's update): hub `corner-hub:0.1.0-rc.3`, all 4 services healthy, `hub.json` hostname `brook`, theme.css serves "clarence".
- Headless Firefox screenshots: sign-in (night), home (golden), admin (noon); footer moved into a glass pill after one showed it unreadable on bright fog.

**Not verified**
- Theme editor and live mood switching in a real browser (First thing, step 4).

**Owner decisions**
- "start on the admin page", "start on themes in admin", "start on the clarence theme", "tag v0.1.0-rc.3 for brook".
- Not ported: Clarence's animated canvas backdrop (stills instead); offered as a later item, no answer yet.
- T-024 plan: "Start the plan" (D-024, D-025 recommendations taken).

**Notes**
- Merge commands must include `-R TLaw763/corner-server` (AGENTS §6).
- A preview restart after a rebuild hit a leftover `next-server` child on port 3080 (lesson updated).

## Archive
- [2026-12-19 T-033 Kuma ready](../docs/session-notes/2026-12-19-kuma-ready.md)
- [2026-12-19 public image, hub sign-in](../docs/session-notes/2026-12-19-public-image-hub-signin.md)
- [2026-12-17 storage, no-terminal requirement](../docs/session-notes/2026-12-17-storage-no-terminal.md)
- [2026-12-17 hub proxy, Phase 1 plan](../docs/session-notes/2026-12-17-hub-proxy-phase1.md)
- [2026-12-17 plugin installs](../docs/session-notes/2026-12-17-plugin-installs.md)
- [2026-12-16 corner CLI](../docs/session-notes/2026-12-16-corner-cli.md)
- [2026-12-16 brook install](../docs/session-notes/2026-12-16-brook-install.md)
- [2026-12-13 bootstrap](../docs/session-notes/2026-12-13-bootstrap.md)
