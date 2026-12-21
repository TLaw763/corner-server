# Install 07: anime

After [06-downloads](06-downloads.md). Turns on the `anime` module ([modules/anime](../../modules/anime/README.md), T-026). Commands are for **brook** from the Fedora laptop. Nothing here needs sudo. The **Anime** dock item needs a hub release that has it (`v0.1.0-rc.9` or later).

## 1. Copy the new files (laptop)
```bash
cd ~/Documents/[01]code-projects/corner-server
git switch main && git pull --ff-only
tar -cf - VERSION cli core modules hardware | ssh brook 'rm -rf corner-server && mkdir corner-server && tar -xf - -C corner-server'
```

## 2. Turn it on
Put it before `[modules.downloads]`: the dock follows this order.
```bash
ssh brook 'grep -q "^.modules.anime" /srv/corner/site.toml || sed -i "s/^\[modules.downloads\]/[modules.anime]\n\n&/" /srv/corner/site.toml'
ssh brook 'sed -i "s/^hub_tag = .*/hub_tag = \"0.1.0-rc.9\"/" /srv/corner/site.toml'
ssh brook .local/bin/corner up
```
For English dubs only, add `audio = "dub"` under `[modules.anime]` (choices: `any`, `dub`, `japanese`, `dual`).

Success: these lines among the setup lines:
```
setup anime/sonarr: Sonarr ready for anime: /data/media/anime, new requests use HD-1080p
setup anime/jellyfin: Jellyfin: 'Anime' library
```

## 3. Look
- `http://brook.local`: **Anime** in the dock. Search one, **Request…**, pick seasons.
- **Audio** under the seasons (Original, English dub, Both in one file) needs the hub release after `v0.1.0-rc.9` (T-039).
- Sonarr (`:8989`): the show has the tag `anime` and sits under `/data/media/anime`; qBittorrent (`:8080`) shows its downloads under **anime**.
- Shows you already had stay in `tv/` until you move them (module README, Notes).
