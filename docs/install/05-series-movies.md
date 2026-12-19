# Install 05: series (and movies)

After [03-core](03-core.md) (and [04](04-storage.md)). Turns on the `series` module, which is Sonarr ([modules/series](../../modules/series/README.md), T-024). `movies` (Radarr) follows the same steps once it exists. Commands are for **brook** from the Fedora laptop. Nothing here needs sudo.

**What you get now:** Sonarr set up, a Jellyfin **Shows** library, and Jellyfin refreshed when episodes arrive. **Not yet:** downloading, which comes with the `downloads` module (T-025).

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

## 3. Turn series on and start it
```bash
ssh brook 'printf "\n[modules.series]\n" >> /srv/corner/site.toml'
ssh brook .local/bin/corner up
```
Success: the status table lists `sonarr` as healthy, and the setup lines end with:
```
setup series/sonarr: Sonarr ready: shows in /data/media/tv, quality HD-1080p
setup series/jellyfin: Jellyfin: 'Shows' library, refreshed by Sonarr
```
If the second line says `skipped: needs a Jellyfin API key`, do step 2, then run `corner up` again. The first start pulls Sonarr's image (about 210 MB).

## 4. Look (browser)
- `http://brook.local:8989`: Sonarr, with no sign-in from home. Under Settings → Media Management you'll see the root folder `/data/media/tv`; under Settings → Connect, `Jellyfin`.
- Jellyfin → Dashboard → Libraries: **Shows**, on `/data/media/tv`.

Settings, such as `port` or `quality = "720p"`, go under `[modules.series]` in `/srv/corner/site.toml` (see the module README). Run `corner up` after changing one.
