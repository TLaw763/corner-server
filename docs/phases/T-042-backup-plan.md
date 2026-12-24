# Slice plan: T-042 backups on the install, desktop later

> Approved 2026-12-24 (owner: "You can proceed with t-042"). Split off T-027 and moved ahead of it: every release so far went onto brook with no built-in way back, and `corner update` / `rollback` need this first.

- **Tracker item / phase:** T-042 · Phase 1
- **Decisions it depends on:** D-003 (data folder), D-022 (root only at install and host updates), D-032 (where backups go)
- **Branch:** `feat/T-042-backup`

## Behaviour
- **Before:** nothing is backed up. Losing or damaging `/srv/corner` means setting every app up again and losing watch history, requests and hub accounts' settings.
- **After:** `corner backup` saves the install's settings and app databases to `/srv/corner/backups/`, every night and on demand. `corner restore` puts one back. When the owner's desktop is on, it fetches copies for itself (T-045).

## What a copy on the same disk does and doesn't cover
| Problem | Covered by T-042 | Covered once the desktop has copies (T-045) |
|---|---|---|
| A bad update or a failed migration | yes | yes |
| A damaged app database, a setting deleted by mistake | yes | yes |
| brook's SSD dies, or brook is lost or stolen | **no** | yes |

brook has one disk (D-020). Until T-045 runs, this is an undo button, not disaster recovery, and `corner doctor` says so.

## Changes
| Area | Files or components | What changes |
|---|---|---|
| CLI | new `cli/corner/backup.py`, `cli/corner/cli.py` | `corner backup [--list]`, `corner restore <name>`. Python stdlib only (D-001) |
| what goes in | module contract: `[backup]` in `module.toml` | Each module lists its state folders and what to skip (caches, logs, transcodes, artwork that is fetched again). Core lists `site.toml`, installed plugins, the hub, Jellyfin, Kuma |
| databases | `backup.py` | SQLite files are copied with SQLite's own online backup (`sqlite3.Connection.backup`), then checked with `PRAGMA integrity_check`. Copying a live database file directly can give a damaged copy |
| keeping | `[core] backup_daily = 7`, `backup_weekly = 4` | Older ones are removed only after a new one passes its check. Refuses to start if it would push the disk under `min_free_gb` |
| nightly run | user-level systemd timer | Runs as the install's user. It needs lingering switched on once (`loginctl enable-linger`): one sudo command, run by the owner as a host update (D-022, R-006). T-027's host bridge needs the same |
| health | `corner doctor`, `/admin` | Age and size of the last good backup; a warning after 48 h, and one while no other machine has a copy |

**Media is not backed up:** it doesn't fit, and it can be downloaded again. **`.env` is not in the backup:** secrets stay only where the apps read them. The archive still holds app databases, and those contain password hashes and app keys, so the folder is owner-only (`700`, files `600`) and is never put on the Samba share.

## As built (2026-12-24), where it differs
- `[backup]` has three lists: `folders`, `skip`, and `stays` (not saved, but kept by a restore on the same machine: posters, the hub's session key).
- **A plugin's own data isn't saved**, only the plugin itself: its container writes as another user, so corner couldn't put the files back properly.
- Backups made by hand are never removed automatically; only nightly ones are thinned out.
- `corner restore --undo` puts back what a restore replaced, and `restore` runs `corner up` itself.
- `corner up` turns the timer on once lingering is on; host setup turns lingering on for new installs.
- Skip lists come from the apps' known layouts. Sizes on brook aren't measured yet.

## What's left (written 2026-12-24 for the next session)
Code: `cli/corner/backup.py` (what goes in, archive, restore, undo, keeping), `cli/corner/nightly.py` (timer), `cmd_backup` and `cmd_restore` in `cli/corner/cli.py`, `hub/src/core/backups.ts`. Tests: `cli/tests/test_backup.py`, `hub/src/core/backups.test.ts`.

1. **Done:** the owner's OK for the CI drill (2026-12-24: "if its free we can proceed, just be aware of usage"; it is, while the repo is public). It starts real containers and runs `sudo loginctl enable-linger "$USER"`, on GitHub's throwaway runner only.
2. **Done:** `scripts/ci-core-up.sh`. Its check "hub's /data holds only hub.json" fails now: `corner up` also writes `backups.json` there. Expect exactly those two files.
3. **Done:** `scripts/ci-backup-drill.py HUB_IMAGE:TAG`, as its own CI job beside `core` so CI takes no longer. It must refuse to run unless `CI=true`: it changes the account's systemd timers. Site: core, `series`, `movies`, `downloads`, with the ports `ci-core-up.sh` uses.

   | Step | Must hold |
   |---|---|
   | `corner up`, Jellyfin's wizard by API, `jellyfin.set_login`, `seerr.set_owner`, `corner up` | says `nightly backup on` |
   | Add a Jellyfin user, a Sonarr show and an active hub theme, then `corner backup` | no `warn:` line; services still running; all 7 databases in it (hub, Jellyfin, Kuma, Sonarr, Radarr, Prowlarr, Seerr); no `.env`, `session.key`, logs, `-wal` or `-shm` |
   | Print the 12 largest files saved | shows what the skip lists miss; adjust `[backup]` |
   | Start the timer's service through `systemctl --user` | a `nightly-…` file; `corner doctor` says nightly is on |
   | Add another user, delete the show, change the theme, `corner restore NAME --yes` | the earlier state is back; the hub cookie from before still works; `.env` unchanged; `corner logins --check` passes |
   | `corner restore --undo --yes` | the later state is back |
   | New disk: keep only a copy of the archive, a fresh data folder and `site.toml`, `corner restore /path/to/copy --yes` | user, show and theme are back; new keys in `.env`; `corner logins set jellyfin` works again; `corner up` skips no step |
   | Reset Kuma's password in its container, then give it to corner | `node extra/reset-password.js --new-password=…` (read in Kuma 2.5.13's source) works, and corner can use the new login |
   | `backup_nightly = false`, `corner up` | the timer is gone |
4. **Done:** the drill passes (PR #34, `e2cf847`, 2026-12-24, about 3 minutes). Its first run found a real fault on a new disk: Sonarr and Radarr start with the old qBittorrent password, get banned, and are then refused with the right one. The `download-client` step now restarts qBittorrent once and saves again. No stock app's database gave a "not fully checked" note, and nothing large needs skipping (the test backup was 1 MB).
5. **Done:** `/code-review` (8 findings, fixed), PR #34, install 08 updated.
6. **After the merge and a release, the owner on brook:** install 08 §1 and §2; the next day `corner backup --list` shows a nightly one; note the size; one restore before T-027 starts.

**Watch for:** `integrity_check` on the real databases. One that needs the app's own sort order gives a note, not an error, and then `corner doctor` would warn every day. If that happens with a stock app, decide how to say it once.

**Running the checks on imac-server:** ports are in `context/environment.md`; the CLI suite is `python3 -m unittest discover -s cli/tests -t cli`.

## Checks
- **Data:** `restore` stops the affected services and moves the current folders aside (`backups/.before-restore-<time>/`) before putting anything back, so a restore can itself be undone.
- **Restoring on the same machine:** `.env` is still there, so everything signs in as before.
- **Restoring on a new disk:** corner makes new app keys; the owner runs `corner logins set jellyfin` once and resets Kuma's password. Proven in the CI drill (2026-12-24).
- **Effect on existing users:** none while backing up; a restore stops the services for a few minutes.

## Risks
- **Size not known yet:** measure `/srv/corner/apps/*` on brook first (read-only) and settle each module's skip list from that.
- **A new module forgets `[backup]`:** CI fails for a module with a data folder and no `[backup]` entry.

## Verification plan
- **Unit:** choosing files, keeping and removing, refusing on low space, a damaged database refused.
- **CI (real apps):** `corner up`, make a Jellyfin user, a Sonarr show and a hub theme, back up **while running**, wipe the data folder, restore, `corner up`, check all three are back.
- **Owner on brook:** `corner backup`, `corner backup --list`, next day check the nightly one ran; one restore before T-027 starts.

## Rollback
Revert the PR and disable the timer. Existing archives are plain `.tar.gz` files and stay readable without corner.

## T-045: the desktop as the preferred place (later)
- **The desktop fetches; brook doesn't send.** A timer on the desktop runs `rsync` over Tailscale whenever it's on. brook needn't know when that is, and holds no login for the desktop, so a problem on brook can't delete the desktop's copies.
- brook keeps making its own nightly copies, so days the desktop is off are caught up at the next start.
- The desktop gets its own SSH key on brook that can only read `backups/`.
- Comes after T-042.

## Out of scope
`corner update`, `rollback` and the Update button (T-027, next). Backing up media. Cloud storage.
