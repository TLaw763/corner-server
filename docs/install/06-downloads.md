# Install 06: downloads

After [05-series-movies](05-series-movies.md). Turns on the `downloads` module ([modules/downloads](../../modules/downloads/README.md), T-025): qBittorrent, Prowlarr and FlareSolverr, set up for Sonarr and Radarr, and Seerr for requests (step 6). Commands are for **brook** from the Fedora laptop. Nothing here needs sudo.

**What you get now:** Sonarr and Radarr can download. Prowlarr has the indexers you list, and both apps get them; qBittorrent seeds to Clarence's limits, then Sonarr and Radarr tidy up. With step 6 and hub rc.7 or later: **Request** in the hub's series and movies pages, and a **Downloads** dock item.

## 1. Copy the new files (laptop)
```bash
cd ~/Documents/[01]code-projects/corner-server
git switch main && git pull --ff-only
tar -cf - VERSION cli core modules hardware | ssh brook 'rm -rf corner-server && mkdir corner-server && tar -xf - -C corner-server'
```
Success: no output.

## 2. Pick your indexers
Public sites only, by **Prowlarr's name** for them (D-027). corner ships no list. If you don't know the names yet, start with none: turn the module on with an empty list, open Prowlarr (step 4) → Indexers → **Add indexer** and look up the names there, then add them to the list and run `corner up` again. Sites that need an account are added in Prowlarr's own page, not here.

## 3. Turn the module on and start it
Write the section with your list in place of the example names (leave `[]` for none):
```bash
ssh brook 'printf "\n[modules.downloads]\nindexers = []\ncloudflare_indexers = []\n" >> /srv/corner/site.toml'
ssh brook .local/bin/corner up
```
Skip the `printf` if `grep modules /srv/corner/site.toml` already shows `[modules.downloads]`. To edit the lists later: `ssh -t brook nano /srv/corner/site.toml`, for example `indexers = ["Site One", "Site Two"]`, then `corner up` again.

Success: the status table lists `qbittorrent`, `prowlarr` and `flaresolverr` as healthy, and the setup lines end with:
```
setup downloads/qbit-password: qBittorrent's settings made with corner's password
setup downloads/qbittorrent: qBittorrent ready: seeding stops at ratio 2, 7 days or 24 h idle
setup downloads/download-client: Sonarr and Radarr download through qBittorrent
setup downloads/prowlarr: Prowlarr ready: Sonarr and Radarr synced, 0 indexers
```
(with your count of indexers, and a line `indexer … added` for each one). The first start pulls about 1.2 GB of images (FlareSolverr alone is about 750 MB). If the `prowlarr` step says a name is unknown or needs an account, fix the list and run `corner up` again; the rest is already set up.

## 4. Look (browser)
- `http://brook.local:9696`: Prowlarr, no sign-in from home (the hub's admin page can turn that on). Indexers lists yours; Settings → Apps shows **Sonarr** and **Radarr** (Full Sync); Settings → Indexers shows **FlareSolverr**.
- `http://brook.local:8080`: qBittorrent, the same. Categories **tv** and **movies** on the left.
- Sonarr (`:8989`) and Radarr (`:7878`) → Settings → Download Clients: **qBittorrent**; Settings → Indexers: your indexers, marked `(Prowlarr)`.

## 5. Try it
In Sonarr, add a show (Series → Add New), with "Start search for missing episodes" ticked. Within a minute or so the episodes appear in Activity → Queue and in qBittorrent under **tv**. When one finishes, Sonarr imports it into `/srv/media/tv`, Jellyfin's **Shows** library picks it up, and it plays. Radarr works the same way for a movie. Or request it from the hub (step 6).

Settings (ports, seeding limits, queue sizes) go under `[modules.downloads]` in `/srv/corner/site.toml` (see the module README). Run `corner up` after changing one.

## 6. Seerr: requests (T-025 B)
If you turned the module on before Seerr came (2026-12-20), copy the new files first (step 1), then `ssh brook .local/bin/corner up`: it starts Seerr (about 540 MB to pull) and says `setup downloads/seerr: skipped: Seerr needs its owner account first`. Then, once:
```bash
ssh -t brook .local/bin/corner logins set seerr
```
Type your Jellyfin **admin** username and password. Success: `Seerr's owner account is <you>. Run corner up: it sets up the rest of Seerr.` corner keeps no password (D-029). Then:
```bash
ssh brook .local/bin/corner up
```
Success: the setup lines end with `setup downloads/seerr: Seerr ready: requests go to Sonarr and Radarr; N users`, after a line per Jellyfin user (`(admin: approves requests)` for Jellyfin admins, `(requests wait for an admin)` for the others, D-030).

Look: `http://brook.local:5055`, sign in with your Jellyfin login. Search a movie and **Request** it: as an admin it goes straight to Radarr (Radarr → Movies shows it, searching your indexers). Someone who isn't a Jellyfin admin sees theirs as **Pending** until you approve it under **Requests**.

In the hub (rc.7 or later): **Movies** → search a title → **Request**; for a show, **Request…** opens its page with its seasons ticked. The card then says **Requested** (or **Waiting for approval**), then **Downloading n%**, and the **Downloads** dock item shows the progress. If the hub's pages say `Requests aren't set up yet`, the owner account step above hasn't been done.

## 7. Requests and Downloads in the hub (hub release `v0.1.0-rc.7`)
The hub's **Request** buttons and **Downloads** dock item (T-025 C) come with hub `v0.1.0-rc.7`. After step 6, from the laptop:
```bash
cd ~/Documents/[01]code-projects/corner-server
git switch main && git pull --ff-only
tar -cf - VERSION cli core modules hardware | ssh brook 'rm -rf corner-server && mkdir corner-server && tar -xf - -C corner-server'
ssh brook 'sed -i "s/^hub_tag = .*/hub_tag = \"0.1.0-rc.7\"/" /srv/corner/site.toml'
ssh brook .local/bin/corner up
```
Success: the status table lists `hub` as healthy (the new `core/compose.yml` hands it Seerr's key, so `corner up` restarts it). Then at `http://brook.local`: the dock has **Downloads**, and Movies → search a film shows **Request** on films you don't have. If a details page says `Requests aren't set up yet`, step 6's `corner logins set seerr` hasn't been done: do it, then `corner up` again.

Next: [07-anime](07-anime.md).
