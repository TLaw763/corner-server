# Install 08: backups

After [03-core](03-core.md). corner saves the install's settings and app databases into `/srv/corner/backups/`, every night at 04:15 and whenever you ask (T-042, D-032). The services keep running while it does.

**What this covers:** a bad update, a damaged database, a setting changed or deleted by mistake. **What it doesn't:** the disk failing or the machine being lost, because the backups are on the same disk. Another machine will fetch copies later (T-045); until then `corner doctor` and the hub's admin page say so.

| Saved | Not saved |
|---|---|
| `site.toml`, installed plugins | Films, shows and other media |
| The hub's, Jellyfin's, Kuma's, Sonarr's, Radarr's, Prowlarr's, Seerr's and qBittorrent's settings and databases | `.env` (passwords and keys), the hub's session key |
| | Logs and caches; posters (a restore on the same machine keeps the ones it has) |
| | A plugin's own data folder |

The files are readable only by the install's user. They still hold password hashes and some app keys, so treat a copy as private.

## 1. Turn on the nightly backup (owner, sudo, once)
```bash
ssh -t brook sudo loginctl enable-linger enigmic
```
Success: no output. It lets this user's timers run while nobody is logged in. New installs get it from host setup.
```bash
ssh brook .local/bin/corner up
```
Success: one line says `nightly backup on, every night at 04:15`.

## 2. Make one now
```bash
ssh brook .local/bin/corner backup
```
Success: a line per folder with its size, then `saved /srv/corner/backups/manual-….tar.gz`. If a database is damaged it says which one, saves nothing and leaves the older backups alone.
```bash
ssh brook .local/bin/corner backup --list
```

corner keeps the last nightly backup of each of 7 days and 4 weeks (`backup_daily`, `backup_weekly` in `[core]`; `backup_nightly = false` turns it off). Backups made by hand stay until you delete them.

## 3. Put one back
Take a name from the list; this one is an example:
```bash
ssh -t brook .local/bin/corner restore nightly-2026-12-24_041500
```
It checks the whole backup first, says what goes back and asks. Then it stops the services, puts the files back and starts everything again. Everything changed since that backup goes back too, for example watch history and requests.

What it replaced is kept in `/srv/corner/backups/before-restore-…/`. To go back to that:
```bash
ssh -t brook .local/bin/corner restore --undo
```
Delete that folder once you're sure. corner never deletes it by itself.

## 4. On a new disk
Set the machine up again to the end of [03-core §2](03-core.md) (no `site.toml` needed: it's in the backup), copy the backup file onto it, and give `corner restore` its path, for example `corner restore /home/enigmic/manual-2026-12-24_120000.tar.gz`. corner makes new secrets, so afterwards:
- run `ssh -t brook .local/bin/corner logins set jellyfin`, then `ssh brook .local/bin/corner up`;
- reset Uptime Kuma's password: `ssh -t brook docker compose -p corner exec uptime-kuma node extra/reset-password.js` asks for a new one and ends with `Password reset successfully.`; then give it to corner with `ssh -t brook .local/bin/corner logins set kuma`.

The restore itself ends with a few `skipped: needs a Jellyfin API key` lines; those two steps clear them. If it says it's restarting qBittorrent once, that's expected: Sonarr and Radarr tried their old password too often, and the restart lets them in again.

**Tried so far:** CI runs all of this against the real apps with a small test library (T-042, 2026-12-24): backup while running, the nightly timer, restore, undo, and a new data folder with only the backup file left. There Kuma's password was given on the command line (`--new-password=…`), not typed in. On brook (2026-12-25) a backup took 3 seconds and 21 MB. **Not tried yet:** a restore on a real install.
