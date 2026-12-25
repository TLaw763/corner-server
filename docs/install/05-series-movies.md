# Install 05: series and movies

After [03-core](03-core.md) (and [04](04-storage.md)). Turns on the `series` module (Sonarr, [modules/series](../../modules/series/README.md)) and the `movies` module (Radarr, [modules/movies](../../modules/movies/README.md)), T-024. Turn on one or both. Commands are for **brook** from the Fedora laptop. Nothing here needs sudo.

**What you get now:** Sonarr and Radarr set up, Jellyfin **Shows** and **Movies** libraries, and Jellyfin refreshed when episodes or movies arrive. **Not yet:** downloading, which comes with the `downloads` module: [install 06](06-downloads.md) (T-025).

## 1. Copy the new files (laptop)
```bash
cd ~/Documents/[01]code-projects/corner-server
git switch main && git pull --ff-only
tar -cf - VERSION cli core modules hardware | ssh brook 'rm -rf corner-server && mkdir corner-server && tar -xf - -C corner-server'
```
Success: no output.

## 2. corner's Jellyfin key (once)
Skip this if `ssh brook .local/bin/corner logins jellyfin --check` already says `key works`.
```bash
ssh -t brook .local/bin/corner logins set jellyfin
```
Type your Jellyfin admin username and password. Success: `saved: Jellyfin API key "corner"`. Only the key is kept (D-024).

## 3. Turn the modules on and start them
```bash
ssh brook 'printf "\n[modules.series]\n" >> /srv/corner/site.toml'
ssh brook 'printf "\n[modules.movies]\n" >> /srv/corner/site.toml'
ssh brook .local/bin/corner up
```
Skip a `printf` line if that module is already on (`grep modules /srv/corner/site.toml` shows it); a second `[modules.series]` line makes site.toml invalid. Success: the status table lists `sonarr` and `radarr` as healthy, and the setup lines end with:
```
setup series/sonarr: Sonarr ready: shows in /data/media/tv, quality HD-1080p
setup series/jellyfin: Jellyfin: 'Shows' library, refreshed by Sonarr
setup movies/radarr: Radarr ready: movies in /data/media/movies, quality HD-1080p
setup movies/jellyfin: Jellyfin: 'Movies' library, refreshed by Radarr
```
If a `jellyfin` line says `skipped: needs a Jellyfin API key`, do step 2, then run `corner up` again. The first start pulls Sonarr's and Radarr's images (about 210 MB and 230 MB).

## 4. Look (browser)
- `http://brook.local:8989`: Sonarr, with no sign-in from home (the hub's admin page can turn that on). Under Settings → Media Management you'll see the root folder `/data/media/tv`; under Settings → Connect, `Jellyfin`.
- `http://brook.local:7878`: Radarr, the same way: root folder `/data/media/movies`, connection `Jellyfin`; Settings → Profiles → HD-1080p has no Remux.
- Jellyfin → Dashboard → Libraries: **Shows** on `/data/media/tv`, **Movies** on `/data/media/movies`.

Settings, such as `port` or `quality = "720p"`, go under `[modules.series]` or `[modules.movies]` in `/srv/corner/site.toml` (see the module README). Run `corner up` after changing one.

## 5. Series and Movies in the hub (after hub release `v0.1.0-rc.4`)
The hub's **Series** and **Movies** panels (T-024 D) come with a new hub image. Once `v0.1.0-rc.4` is released, from the laptop:
```bash
cd ~/Documents/[01]code-projects/corner-server
git switch main && git pull --ff-only
tar -cf - VERSION cli core modules hardware | ssh brook 'rm -rf corner-server && mkdir corner-server && tar -xf - -C corner-server'
ssh brook 'sed -i "s/^hub_tag = .*/hub_tag = \"0.1.0-rc.4\"/" /srv/corner/site.toml'
ssh brook .local/bin/corner up
```
Success: the status table lists `hub` as healthy. The new `core/compose.yml` hands the hub its keys, so `corner up` restarts it. Then, in the browser at `http://brook.local`: the dock has **Series** and **Movies**. Each has **Find a …**: search "severance" under Series and you'll see results, with nothing to add yet. Each also has its library: empty until something is in `/srv/media/tv` or `/srv/media/movies` and Jellyfin has scanned it. If a panel says the hub has no Jellyfin key, do step 2, then `corner up` again.
