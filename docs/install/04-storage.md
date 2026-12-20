# Install 04: storage and the media share

After [03-core](03-core.md). brook keeps its media on the system disk (D-020): `/srv/media`, on the same 470 GB SSD as the OS. A second drive, a two-disk pool and the nightly mover come later (T-029), when one is added.

**Every `sudo` command is run by the owner** (R-006).

## 1. Check the install (laptop, no sudo)
```bash
ssh brook .local/bin/corner doctor
```
One line per check, ending with `all good`, or `works, with warnings above`. Each `warn` or `FAIL` line says what to do. It checks:
- the data folder (`/srv/corner`) and the media folder (`/srv/media`) exist and are writable by you;
- free space on each disk: a warning under 60 GB, a failure under 10 GB. `corner up` refuses to start under 10 GB, because the OS shares the disk. Both limits are settings: `warn_free_gb` and `min_free_gb` in `[core]`;
- the media folders the enabled modules need (`tv`, `movies`, `downloads/tv`, …) exist and are on one disk, so downloads are hardlinked into the library instead of copied (`corner up` makes them);
- Docker answers, and no other program holds the install's ports.

`corner doctor` changes nothing. Run it whenever something looks wrong.

## 2. Share the media folder on the home network (owner, sudo, once)
So you can copy files onto brook from the laptop's file manager:
```bash
ssh -t brook sudo corner-server/core/host/setup.sh samba
ssh -t brook sudo smbpasswd -a enigmic
```
- The first command installs Samba, shares `/srv/media` as `media`, and opens port 445 to the private address ranges only. Success ends with `==> done: samba` and the next command to run.
- The second asks twice for a **Samba password** for `enigmic`. It can differ from the login password, and it isn't stored in any repo file.

Then, on the laptop: Files → **Other Locations** → *Connect to Server*: `smb://brook.local/media`, user `enigmic`, the Samba password. Copy a file into `tv/` or `movies/`; Jellyfin picks it up after a library scan.

What the share allows: only members of the `sambashare` group (the setup adds `enigmic`), each with their own Samba password, SMB2 or newer, no guests, no NetBIOS. Files copied in belong to `enigmic`, so the apps (which run as the same user) can read and move them.

To remove it: `ssh -t brook sudo apt purge samba`, then delete the `corner: Samba (LAN)` rules with `ssh -t brook sudo ufw status numbered` and `sudo ufw delete <number>`. The media files stay.

Next: [05-series-movies](05-series-movies.md) to turn on Sonarr (and later Radarr).
