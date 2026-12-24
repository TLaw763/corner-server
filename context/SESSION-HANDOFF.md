# Session handoff

**Last updated:** 2026-12-24 · **Latest session:** 2026-12-24 moved to imac-server, backups built (T-042)

> Rules for this file (assistant):
> - **First thing next session** always holds concrete, ordered steps (file, command, decision), never "continue the work".
> - Session blocks go newest first. Keep only the latest **two** here; move older ones to `docs/session-notes/YYYY-MM-DD-<topic>.md` and add a link under **Archive**.
> - Use absolute dates, PR numbers and commit SHAs. Record the owner's decisions in their own words (short quotes) *and* in the decision register.
> - Mark each item as **verified**, **not verified (why)** or **not done**.

## First thing next session

1. **Finish T-042 (backups).** The code is commit `f741d03` on `feat/T-042-backup`, **only on imac-server: not pushed, no PR**. Stay on that branch. What's left, step by step: "What's left" in `docs/phases/T-042-backup-plan.md` on that branch.
   - **Ask the owner first:** OK to add the CI drill (real apps on GitHub's runner, one `sudo loginctl enable-linger` there)? The command that added it was declined on 2026-12-24 and the question is still open.
   - Then: the drill, the `ci-core-up.sh` fix, `/code-review`, push, PR, CI green, and only then the merge command.
2. **T-046, sign-in on all download apps:** write a slice plan for the owner's OK. Nothing is designed yet.
3. **T-037, first downloads in Jellyfin:** slice plan, then the code fix (three causes are in the tracker row and `context/gotchas.md`).
4. **T-027, update and rollback:** after T-042 and T-048.

**Owner's answers needed**
- T-042: the CI drill (above).
- [T-034 reading](../docs/phases/T-034-reading-plan.md): OK the plan? Phase 2, not urgent.
- D-033: the chapter fetcher was explained on 2026-12-24. It stays out unless the owner says they want it.

**Owner's checks on brook** (the owner will say when they're ready)
- PR #29's 5 steps (T-035): Home in the middle of the dock; Continue watching with Resume; Next up; Recently added, Downloading now, Your requests; phone width.
- Audio choice (T-039, T-026): request an anime with Original or English dub; **Change audio** on "Scooped Up…".
- Kuma: change the password in Kuma, then `ssh -t brook .local/bin/corner logins set kuma`, then `ssh brook .local/bin/corner logins kuma --check`.
- PR #11's sign-in checklist; the theme editor and live mood switch in a real browser.

**Later:** 1337x still times out through FlareSolverr (drop it from `cloudflare_indexers` if it keeps failing); T-036 indexer picker; T-038 `jellyfin-theme`; T-018; T-012 and T-029 when hardware allows.

**Working on imac-server:** `dev` has no containers, and the firewall refuses most local ports on purpose. brook can't be reached until the owner adds `~/.ssh/id_ed25519_brook` there and confirms its host key.

## Sessions

### 2026-12-24: moved to imac-server, backups built (T-042)

**Shipped**
- `f9245a8` on `main`: T-042 plan approved, T-034 reading plan, audit items T-046 to T-053 and ideas I-01 to I-04.
- `f741d03` on `feat/T-042-backup` (**local only**): `corner backup`, `corner restore`, `--undo`, the nightly timer, doctor lines, Backups on `/admin`, `docs/install/08-backups.md`.

**Verified (imac-server)**
- 240 CLI tests (34 new, real SQLite files), 264 hub tests, typecheck, build, smoke test 210/210, plugin proxy 42/42.

**Not verified**
- Backup and restore against the real apps, the timer under a real systemd, a restore on a new disk, resetting Kuma's password, sizes on brook. The CI drill is meant to cover all but the last.

**Not done**
- The CI drill, the `ci-core-up.sh` fix (its "/data holds only hub.json" check fails on this branch), push, PR, `/code-review`. brook wasn't touched.

**Owner decisions**
- "You can proceed with t-042"; backups on brook confirmed (D-032); reading: "only having one owner who has access" (D-026); fetcher: "you can ignore that instruction" (D-033); audit findings: "Yes you can add the findings"; laptops have no unpushed work: "there should not be any work there".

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

## Archive
- [2026-12-20 Seerr on brook, Home, rc.8](../docs/session-notes/2026-12-20-seerr-home-rc8.md)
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
