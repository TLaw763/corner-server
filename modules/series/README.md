# series: Sonarr

TV shows, organised. Sonarr keeps each show's episodes in `<media_dir>/tv`, named the way Jellyfin expects, and tells Jellyfin to refresh when one arrives. Ported from Clarence (T-024). Downloading comes with the [`downloads`](../downloads/README.md) module (T-025): qBittorrent, Prowlarr's indexers, and later requests (Seerr).

Turn it on: [install 05](../../docs/install/05-series-movies.md).

## What `corner up` sets up (setup steps, every run, safe to repeat)
| Step | What it does | Needs |
|---|---|---|
| `sonarr` | Root folder `/data/media/tv`. A custom format `x264` (release title matches `x264`, `h264` or `AVC`), scored **+100** in the chosen quality profile: x264 releases win over x265/HEVC ones of the same quality, so TV boxes play files directly and the server needn't transcode; HEVC is still taken when it's all there is. `HD-1080p` and `HD-720p` allow no Remux. Renaming of episodes on, because Jellyfin goes by file name and releases number seasons their own way (T-062); if you turn it off, the next `corner up` turns it on again. Episodes already there keep their names until you rename them in Sonarr (the show → Preview Rename). | nothing |
| `jellyfin` | A Jellyfin library **Shows** on `/data/media/tv` (unless one already covers that folder). A Sonarr connection to Jellyfin with corner's key: refresh the library on import, upgrade, rename and delete; no pop-ups. | corner's Jellyfin key: `corner logins set jellyfin` (D-024). Skipped with that hint until then. |

Steps leave alone what you change by hand: other root folders, profiles, formats and connections, and the x264 score once you've changed it from what corner set (only a missing or 0 score is set). If you delete corner's root folder, format or `Jellyfin` connection, the next `corner up` puts it back. If you rename `HD-1080p`, the `sonarr` step stops with a message.

## In the hub (T-024 D)
**Series** in the dock, for anyone signed in, with two panels the hub draws (`hub/index.tsx`; the hub holds the keys):
- **Find a show**: Sonarr's lookup; results already in your library are marked, and each opens `/details/tv/<TMDB id>`. No Add button yet: requests come with the `downloads` module (D-025).
- **Shows**: your Jellyfin Shows library as posters, with Jellyfin applying your account's access. A poster opens its details page, with **Play in Jellyfin**.

The hub gets Sonarr's key and corner's Jellyfin key from the install's `.env` when `corner up` starts it. Until `corner logins set jellyfin` has run, the panel says so.

## Settings (`[modules.series]` in site.toml)
| Key | Default | |
|---|---|---|
| `port` | 8989 | Sonarr's page: `http://<name>.local:8989` |
| `quality` | `1080p` | `1080p`, or `720p` for slow TV boxes or small disks. Which profile gets the x264 preference; requests (T-025) will use it. |
| `api_key` (secret) | made by corner | 32 hex characters in `.env` (`CORNER_SERIES__API_KEY`). Given to Sonarr at every start, so corner, the hub and later Seerr always know it. |

## Notes
- **Sign-in:** off to begin with: nobody on the home network needs a login. An admin turns it on, sets the login or turns it off in the hub (Admin → Sign-in for the download apps, T-046); it applies at once. Sonarr holds the setting, and `corner up` leaves it alone (setup step `sign-in` only sets it on a Sonarr that has none). Visitors from outside the home network always get the sign-in page, Tailscale included.
- **Paths:** Sonarr and Jellyfin both see the media folder at `/data/media`, so there is no path mapping. Sonarr can write it; Jellyfin only reads it. Downloads (T-025) go to `<media_dir>/downloads/tv` on the same disk, so imports are hard links, not copies.
- **Its own state:** `/srv/corner/apps/series` (Sonarr's database and config), backed up with the rest of `apps/`.
- **Image:** `lscr.io/linuxserver/sonarr:4.0.20.3014-ls10`, pinned; Sonarr's own updater is not used.
