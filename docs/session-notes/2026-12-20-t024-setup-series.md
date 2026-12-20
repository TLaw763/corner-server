# Session notes

## 2026-12-20: T-024 A setup steps + Jellyfin key, B series/Sonarr (fedora)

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
