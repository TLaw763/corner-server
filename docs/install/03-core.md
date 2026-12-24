# Install 03: core services

After [02-host](02-host.md). Starts the core on the machine: the hub (`http://<name>.local`), Jellyfin, the Homepage dashboard and Uptime Kuma, with `corner up` (T-020). Commands are for **brook** from the Fedora laptop; on another machine, change the name.

**Every `sudo` command is run by the owner** (R-006). Nothing else here needs root: `corner` runs as the normal user, who is in the `docker` group after host setup.

## 1. Copy the repo's files to the machine (laptop, no sudo)
```bash
cd ~/Documents/[01]code-projects/corner-server
tar -cf - VERSION cli core modules hardware | ssh brook 'rm -rf corner-server && mkdir corner-server && tar -xf - -C corner-server'
ssh brook 'mkdir -p ~/.local/bin && ln -sf ~/corner-server/cli/bin/corner ~/.local/bin/corner && ~/.local/bin/corner --version'
```
Success: `corner 0.1.0`. A command sent as `ssh brook …` doesn't get `~/.local/bin` on its path (Debian adds it only for login shells), so the commands below call `.local/bin/corner` (relative to the home folder). After you log in with `ssh brook`, plain `corner` works too. (Private repo, so a copy instead of `git clone`; `corner update` takes this over in T-027.)

## 2. Media folder (owner, sudo once)
Jellyfin reads media from `/srv/media` (setting `media_dir` in `[core]`), on the system disk (D-020), owned by the normal user:
```bash
ssh -t brook sudo install -d -o enigmic -g enigmic /srv/media
```
Success: no output; `ssh brook ls -ld /srv/media` shows `enigmic enigmic`. Modules make their own folders inside it when `corner up` runs (T-021).

## 3. site.toml (laptop, no sudo)
```bash
ssh brook 'cat > /srv/corner/site.toml' <<'EOF'
[site]
name = "brook"

[core]
media_dir = "/srv/media"
hub_tag = "0.1.0-rc.1"   # the only hub release so far; remove once v0.1.0 is released
EOF
ssh brook .local/bin/corner check
```
Success: `ok: /srv/corner/site.toml (1 module)`. Every `[core]` setting and its default: `core/module.toml` (ports 80, 8096, 3000, 3001).

## 4. Start it
```bash
ssh brook .local/bin/corner up
```
`corner up` renders the files, makes the app folders under `/srv/corner/apps/`, checks that no other program holds the ports, pulls the images (all public, no login needed, D-021; about 1.5 GB the first time; slow on Wi-Fi), starts everything and waits until each service is healthy (up to 5 minutes; Jellyfin's first start is the slow one). It ends with a table and the addresses:

```
hub          http://brook.local/
Jellyfin     http://brook.local:8096/
Homepage     http://brook.local:3000/
Uptime Kuma  http://brook.local:3001/
```

| Command | What |
|---|---|
| `corner status` | each service's state and health (exit 1 if any isn't running) |
| `corner doctor` | checks folders, free space, Docker and ports; changes nothing |
| `corner down` | stop and remove the containers; `/srv/corner` and the media stay |
| `corner up --pull` | pull every image again first |

## 5. First-run setup in the apps (owner, browser)
- **Jellyfin** (`http://brook.local:8096`): its setup wizard. Create the admin user, then add libraries from `/data/media/...` (that's `/srv/media` on the machine, read-only to Jellyfin).
- **Hub** (`http://brook.local`): sign in with that Jellyfin user and password (T-022). Every Jellyfin account can sign in; Jellyfin admins are hub admins. Make more accounts in Jellyfin (Dashboard → Users), not in the hub. Sessions last 90 days; **Sign out** ends one. Two things to know: the hub remembers whether someone is an admin from when they signed in, so after deleting a user or taking away admin in Jellyfin, they stay signed in to the hub as before until they sign out or the session ends (T-032 will check Jellyfin again). And Jellyfin locks an account after a few wrong passwords; a Jellyfin admin unlocks it in Dashboard → Users. The hub makes you wait 30 s after 2 wrong tries for one username, so this rarely happens from the hub.
- **Jellyfin API key for corner** (once, after Jellyfin's wizard; D-024): `ssh -t brook .local/bin/corner logins set jellyfin`, then type the Jellyfin admin username and password. corner signs in once, makes an API key named "corner" in Jellyfin, signs out and keeps only the key (in `/srv/corner/.env`, owner-only); the password is never stored. The media modules' setup steps and the hub use it. Check it any time with `ssh brook .local/bin/corner logins jellyfin --check` (expect `key works`). If the key is deleted in Jellyfin (Dashboard → API Keys), run the `set` command again.
- **Uptime Kuma** (`http://brook.local:3001`): nothing to set (T-033). `corner up` picks its database and makes its admin login the first time; see the login, password included, with `ssh brook .local/bin/corner logins show kuma` (plain `corner logins` and `corner logins --check` keep the password hidden). If someone already made an account in Kuma's own screen, corner leaves it alone and asks once for it, so it can set Kuma up later (monitors come with the modules): run `ssh -t brook .local/bin/corner logins set kuma` and type that username and password.
- **Homepage** (`http://brook.local:3000`): nothing to set; its tiles come from `corner render`. It answers only on `brook.local`, `brook`, `localhost` and `127.0.0.1`, not on the IP address (Homepage's guard against DNS rebinding).

Next: [04-storage](04-storage.md) to copy media in over the network.

## Where things are on the machine
| Path | What |
|---|---|
| `/srv/corner/site.toml` | the install's settings (edit, then `corner up`) |
| `/srv/corner/.env` | secrets, owner-only (empty for now) |
| `/srv/corner/corner.env`, `compose.generated.yml` | written by `corner render`; don't edit |
| `/srv/corner/hub/hub.json` | what the hub shows; the only folder the hub container can see (T-017) |
| `/srv/corner/homepage/` | Homepage's config (tiles written by `corner render`) |
| `/srv/corner/apps/jellyfin`, `apps/uptime-kuma` | the apps' own data (saved by `corner backup`, [08-backups](08-backups.md)) |
| `/srv/corner/modules/` | installed plugins (`corner module install`) |
