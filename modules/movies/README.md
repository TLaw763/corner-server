# movies: Radarr

Movies, organised. Radarr keeps each movie in `<media_dir>/movies`, named the way Jellyfin expects, and tells Jellyfin to refresh when one arrives. Ported from Clarence (T-024); works like [`series`](../series/README.md). **Downloading waits for the `downloads` module (T-025)**, which brings the download client, indexers and requests (Seerr). Until then Radarr can list movies, but has nothing to fetch them with.

Turn it on: [install 05](../../docs/install/05-series-movies.md).

## What `corner up` sets up (setup steps, every run, safe to repeat)
| Step | What it does | Needs |
|---|---|---|
| `radarr` | Root folder `/data/media/movies`. A custom format `x264` (release title matches `x264`, `h264` or `AVC`), scored **+100** in the chosen quality profile: x264 releases win over x265/HEVC ones of the same quality, so TV boxes play files directly and the server needn't transcode; HEVC is still taken when it's all there is. In the same pass, **Remux is turned off** in that profile: Radarr's stock `HD-1080p` allows Remux-1080p (20–40 GB files; Clarence dropped it 2026-12-10). | nothing |
| `jellyfin` | A Jellyfin library **Movies** on `/data/media/movies` (unless one already covers that folder). A Radarr connection to Jellyfin with corner's key: refresh the library on import, upgrade, rename and delete; no pop-ups. | corner's Jellyfin key: `corner logins set jellyfin` (D-024). Skipped with that hint until then. |

Steps leave alone what you change by hand: other root folders, profiles, formats and connections. The x264 score and Remux are set only while the profile has no x264 score yet (missing or 0), so if you change the score or turn Remux back on, it stays that way. If you delete corner's root folder, format or `Jellyfin` connection, the next `corner up` puts it back (deleting the format also turns Remux off again). If you rename `HD-1080p`, the `radarr` step stops with a message.

## In the hub (T-024 D)
**Movies** in the dock, for anyone signed in, with two panels the hub draws (`hub/index.tsx`; the hub holds the keys):
- **Find a movie**: Radarr's lookup; results already in your library are marked, and each opens `/details/movie/<TMDB id>`. No Add button yet: requests come with the `downloads` module (D-025).
- **Movies**: your Jellyfin Movies library as posters, with Jellyfin applying your account's access. A poster opens its details page, with **Play in Jellyfin**.

The hub gets Radarr's key and corner's Jellyfin key from the install's `.env` when `corner up` starts it. Until `corner logins set jellyfin` has run, the panel says so.

## Settings (`[modules.movies]` in site.toml)
| Key | Default | |
|---|---|---|
| `port` | 7878 | Radarr's page: `http://<name>.local:7878` |
| `quality` | `1080p` | `1080p`, or `720p` for slow TV boxes or small disks. Which profile gets the x264 preference; requests (T-025) will use it. |
| `api_key` (secret) | made by corner | 32 hex characters in `.env` (`CORNER_MOVIES__API_KEY`). Given to Radarr at every start, so corner, the hub and later Seerr always know it. |

## Notes
- **Sign-in:** none from inside the home network; visitors from outside get Radarr's login page (`Forms`, `DisabledForLocalAddresses`). Make that login in Radarr (Settings → General) if you ever open it to the internet; corner doesn't.
- **Paths:** Radarr and Jellyfin both see the media folder at `/data/media`, so there is no path mapping. Radarr can write it; Jellyfin only reads it. Downloads (T-025) go to `<media_dir>/downloads/movies` on the same disk, so imports are hard links, not copies.
- **Language:** Radarr's stock profiles want the movie's original language, as on Clarence; corner doesn't change that.
- **Its own state:** `/srv/corner/apps/movies` (Radarr's database and config), backed up with the rest of `apps/`.
- **Image:** `lscr.io/linuxserver/radarr:7.0.3.10918-ls331` (Radarr 7.0.3, the `latest` image on 2026-12-20), pinned; Radarr's own updater is not used.
