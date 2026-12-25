# Session handoff

**Last updated:** 2026-12-25 · **Latest session:** 2026-12-24 to 25 moved to imac-server, backups on brook (T-042), sign-in merged (T-046)

> Rules for this file (assistant):
> - **First thing next session** always holds concrete, ordered steps (file, command, decision), never "continue the work".
> - Session blocks go newest first. Keep only the latest **two** here; move older ones to `docs/session-notes/YYYY-MM-DD-<topic>.md` and add a link under **Archive**.
> - Use absolute dates, PR numbers and commit SHAs. Record the owner's decisions in their own words (short quotes) *and* in the decision register.
> - Mark each item as **verified**, **not verified (why)** or **not done**.

## First thing next session

1. **Finish T-042 on brook** (runs rc.11; nightly run on since 2026-12-25). After 04:15 on 2026-12-26, `ssh brook .local/bin/corner backup --list` must show a `nightly-…` one. Then ask the owner for a time for one test restore, when nobody is watching or downloading: fresh backup, restore that same one, check services, logins, hub and libraries, `corner restore --undo`, check again. To go back to rc.10: `~/corner-server.rc10`, `/srv/corner/site.toml.bak-rc10`, backup `manual-2026-12-25_210447`.
2. **T-046 onto brook** (merged `5079198`, in no release yet), after the test restore. With the owner's go: tag rc.12, install it on brook, then the owner runs the six-step checklist in PR [#35](https://github.com/TLaw763/corner-server/pull/35), on a phone too. Going back to an older version needs the plan's Rollback steps (`docs/phases/T-046-sign-in-plan.md`) if sign-in was changed in the hub.
3. **T-037, first downloads in Jellyfin:** slice plan, then the code fix (three causes are in the tracker row and `context/gotchas.md`).
4. **T-027, update and rollback:** after T-042 and T-048.

**Owner's checks on brook** (the owner will say when they're ready)
- PR #29's 5 steps (T-035): Home in the middle of the dock; Continue watching with Resume; Next up; Recently added, Downloading now, Your requests; phone width.
- Audio choice (T-039, T-026): request an anime with Original or English dub; **Change audio** on "Scooped Up…".
- Kuma: change the password in Kuma, then `ssh -t brook .local/bin/corner logins set kuma`, then `ssh brook .local/bin/corner logins kuma --check`.
- PR #11's sign-in checklist; the theme editor and live mood switch in a real browser.

**Later:** 1337x still times out through FlareSolverr (drop it from `cloudflare_indexers` if it keeps failing); T-036 indexer picker; T-038 `jellyfin-theme`; T-018; T-012 and T-029 when hardware allows.

**Working on imac-server:** `dev` has no containers, and the firewall refuses most local ports on purpose. `ssh brook` works, at home and over Tailscale (since 2026-12-25).

## Sessions

### 2026-12-24 to 25: moved to imac-server, backups on brook (T-042), sign-in merged (T-046)

**Shipped**
- `f9245a8` and `29fde26` on `main`: T-042 plan approved, T-034 reading plan approved, fetcher back in (D-033), audit items T-046 to T-053 and ideas I-01 to I-04.
- PR [#34](https://github.com/TLaw763/corner-server/pull/34), merged by the owner as `8517680`, in `v0.1.0-rc.11`: `corner backup`, `corner restore`, `--undo`, the nightly timer, doctor lines, Backups on `/admin`, `docs/install/08-backups.md`, and the CI drill `scripts/ci-backup-drill.py`.
- PR [#35](https://github.com/TLaw763/corner-server/pull/35), merged by the owner as `5079198`, not released yet: optional sign-in for Sonarr, Radarr, Prowlarr and qBittorrent, set in the hub's `/admin` (T-046).

**Verified**
- imac-server: 251 CLI tests, 264 hub tests, typecheck, build, smoke test 210/210, plugin proxy 42/42. `/code-review`: 8 findings, all fixed.
- CI on `e2cf847`, real apps: backup while running, the nightly run under systemd, restore, undo, restore onto a new disk, Kuma's password reset, nightly off. The first run failed on the new disk: qBittorrent bans Sonarr and Radarr for trying the old password (`context/gotchas.md`); `corner up` now restarts it once and saves again.
- T-046: 257 CLI tests, 276 hub tests, typecheck; `/code-review`: 5 findings, all fixed. CI on `8b6ac47`, real apps: 206 checks, 0 failed (on, wrong and right password, kept after a restart and `corner up`, off).
- brook, 2026-12-25: backed up on rc.10's data with rc.11's code (21 MB, 3 s, every database checked), then rc.11 with `corner up`: exit 0, 10 services healthy, only the hub restarted, `corner logins --check` passes, `corner doctor` warned only about the nightly run and copies being on one disk. Since then the owner turned lingering on, and `corner up` said the nightly backup is on (04:15).

**Not verified**
- On brook: a nightly backup having run (first due 2026-12-26 04:15), a restore, anything of T-046.
- T-046: the admin section at phone width since its fix; the Rollback steps (read in the apps' source, not tried).

**Owner decisions**
- "You can proceed with t-042"; backups on brook confirmed (D-032); reading: "only having one owner who has access" (D-026); reading plan approved and fetcher in: "Add the fetcher back in, reading plan looks good" (D-033, T-044); the CI drill: "if its free we can proceed, just be aware of usage" (it is, while the repo is public); audit findings: "Yes you can add the findings"; laptops have no unpushed work: "there should not be any work there"; sign-in: "a feature that can be enabled and configured in the admin pannel but not a strict requirement" (D-034).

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
