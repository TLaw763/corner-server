# Slice plan: T-021 storage on brook (system disk)

> Approved 2026-12-17, owner: "Continue the build". Phase 1 slice 2 ([Phase 1 plan](../phases/01-core-media-plan.md)). Narrowed by D-020: media on brook's system disk; the two-tier pool, mover and add-a-drive move to T-029 (waits for a drive).

- **Tracker item / phase:** T-021 · Phase 1
- **Decisions it depends on:** D-003 (data in `/srv/corner`, media paths from `site.toml`), D-018 (root steps are commands the owner runs), D-020 (system disk), ADR-0003 (module contract: amended here, see Changes). All Accepted.
- **Branch:** `feat/T-021-storage`

## Behaviour
- **Before:** `/srv/media` is one empty folder the owner makes by hand (install 03 §2). Nothing knows which folders the media modules need, nothing warns when the disk fills up, and copying media onto brook means `scp`.
- **After:**
  - Each module says which media folders it needs. `corner up` creates them under `media_dir` as the user: `tv`, `movies`, `anime`, `downloads/{tv,movies,anime}`, the same layout as Clarence (`media-imac/scripts/media-tree.sh`), so hardlinks from downloads to the library work (same filesystem).
  - `corner doctor` checks the install and says what to fix, in plain lines: data folder and media folder exist and are writable by the user, free space on each (warn under 60 GB, Clarence's `minfreespace`; fail under 10 GB), downloads and library on the same filesystem, Docker reachable, the GHCR login present, and the core's ports free or held by the install itself.
  - `corner up` runs the storage part of doctor first and refuses to start under 10 GB free.
  - A Samba share `media` of `/srv/media` (read-write for the owner's user only, SMB2+, no guest), so files can be copied from the laptop in the file manager. ufw opens 445 to the private ranges only (Samba isn't Docker, so ufw does apply).

## Changes
| Area | Files or components | What changes |
|---|---|---|
| contract | `cli/corner/modules.py`, `docs/adrs/0003-…md` (amended), `docs/modules/` | New optional `[storage] media = ["tv", "downloads/tv"]` in `module.toml`: folders under `media_dir`, relative, no `..`. Plugins may declare them too (they're only folder names). ADR-0003 amended with the date. |
| core | `core/module.toml` | `[storage] media = []` (the core needs only `media_dir` itself) |
| up | `cli/corner/up.py` | Creates each enabled module's media folders before starting; storage checks first. |
| doctor | new `cli/corner/doctor.py`, `cli/corner/cli.py` | `corner doctor [--site]`: the checks above; exit 1 on a failure, 0 with warnings. Each line says what to do. |
| host | `core/host/setup.sh` new step `samba`, `core/host/smb.conf` | Installs Samba, writes the share (from Clarence's `config/smb.conf`, without the games shares), adds the user to `sambashare`, ufw allows 445/tcp from the private ranges. Not in the default steps: the owner runs it by name. |
| tests | `cli/tests/` | Contract (`[storage]` checks), folder creation, doctor with a fake disk-usage function and fake Docker; `bash -n`/shellcheck for the samba step. |
| docs | `docs/install/04-storage.md` (new), `cli/README.md`, `docs/architecture.md`, install 03 §2 | Samba steps (`sudo … setup.sh samba`, then `sudo smbpasswd -a enigmic`), connecting from Fedora's Files (`smb://brook.local/media`), what doctor checks. |

## Checks
- **Data:** no change to existing data; folders are only created, never moved or removed.
- **Security:** the Samba share is only for members of `sambashare` with their own Samba password, SMB2 or newer, no guest, LAN ranges only (plus Tailscale, as the firewall already allows). Samba passwords are set by the owner at a prompt, never in files.
- **Platforms:** brook (Debian 13). The Samba step is plain apt + ufw; checked with `bash -n` and shellcheck in CI, run by the owner.
- **Effect on existing users:** brook only. Clarence untouched.

## Risks
- **The system disk fills up** (OS, Docker images and media share 470 GB): doctor warns at 60 GB and `corner up` refuses under 10 GB, so the OS keeps room. Noticed in `corner status`/doctor output, later on the hub admin page.
- **Permissions:** folders made by Samba copies must stay writable by the apps (same user, PUID/PGID). The share forces the owner's user and group (`force user`), so files copied in are theirs.

## Verification plan
- **Unit:** contract checks, folder creation, doctor rules (free space thresholds, same filesystem, missing login), all without Docker.
- **Integration (CI):** `ci-core-up.sh` also checks the media folders exist after `corner up` and `corner doctor` passes on the throwaway install.
- **Manual checklist (owner, brook):** `corner doctor` all ok; after the series/movies modules exist (T-024), the folders appear; Samba: `ssh -t brook sudo corner-server/core/host/setup.sh samba`, `ssh -t brook sudo smbpasswd -a enigmic`, then open `smb://brook.local/media` in Files and copy a file in; Jellyfin sees it after a library scan.

## Rollback
Revert the PR. On brook: Samba can be removed with `sudo apt purge samba` and `sudo ufw delete allow …`; the media folders stay (they hold the owner's files).

## Out of scope
The two-tier pool, nightly mover and add-a-drive (T-029, waits for a drive). Backups (T-027). Shares for games (Phase 2 games modules).
