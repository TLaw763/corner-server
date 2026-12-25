# downloads: qBittorrent, Prowlarr, FlareSolverr, Seerr

Fetches what Sonarr (`series`) and Radarr (`movies`) want. Prowlarr searches the indexers this install lists, and hands them to both; qBittorrent downloads into `<media_dir>/downloads`; Sonarr and Radarr import into `tv/` and `movies/` as hard links, then remove the torrent once it has seeded enough. FlareSolverr gets Prowlarr through sites behind Cloudflare. Seerr is where people ask for a show or movie: an admin's request goes straight to Sonarr or Radarr, anyone else's waits for an admin to approve it (D-030). Ported from Clarence (T-025). In the hub, people request from the series and movies search and details pages, and the **Downloads** dock item shows what's downloading and what arrived lately ([hub README](../../hub/README.md#requests-and-downloads-t-025)).

Needs `series`, `movies` or both (they provide `media-manager`), and sets up whichever is on. Turn it on: [install 06](../../docs/install/06-downloads.md).

## What `corner up` sets up (setup steps, every run, safe to repeat)
| Step | When | What it does |
|---|---|---|
| `qbit-password` | **before** the containers start | Writes corner's qBittorrent password (from `.env`) into qBittorrent's settings, as the PBKDF2 hash qBittorrent keeps. qBittorrent would otherwise make a random one on its first start and only print it in its log. Changes the file only when the password in it isn't corner's. |
| `sign-in` | **before** the containers start | Prowlarr asks for no login at home, unless its settings already say something else (T-046). |
| `qbittorrent` | after | Downloads go to `/data/media/downloads`; categories **tv** → `downloads/tv` and **movies** → `downloads/movies` (and **anime** → `downloads/anime` with the [`anime`](../anime/README.md) module on), the category picks the folder. Seeding stops at the limits below, then the torrent is stopped, not deleted. Queue sizes below. UPnP off. No sign-in from the home network (`192.168.0.0/16`, `10.0.0.0/8`) to begin with; after that it's the admin's to change in the hub. |
| `download-client` | after | In Sonarr and Radarr: qBittorrent as download client (category `tv` / `movies`; with `anime` on, a second one in Sonarr for shows tagged `anime`), **remove completed** on, completed download handling on, imports as **hard links**. |
| `prowlarr` | after | FlareSolverr as a proxy for indexers tagged `flaresolverr`; Sonarr and Radarr as apps with **Full Sync**, so every indexer in Prowlarr reaches them; then the indexers listed in `indexers` and `cloudflare_indexers` (D-027). |
| `seerr` | after | Needs Seerr's owner account: `corner logins set seerr` once (below); skipped with that hint until then. Then: Seerr uses Jellyfin's show and movie libraries and links people to Jellyfin at `http://<name>.local:<jellyfin port>`; Sonarr and Radarr are its default servers (Clarence's: the quality profile of `series`/`movies`, the `tv`/`movies` folders, season folders, new seasons followed, search as soon as a request is approved, movies when released; with `anime` on, anime gets its own folder, tag and profile); every Jellyfin user is imported. **On the first run only:** new users may request without auto-approve, per-season requests on, and Seerr's own setup screens are marked done. |

## Seerr: requests and who approves them (D-029, D-030)
- **Owner account, once:** `corner logins set seerr` asks for a Jellyfin **admin** login and signs in to Seerr with it; that account becomes Seerr's owner. corner keeps no password: its Seerr API key is one corner made and hands Seerr at every start. `corner logins seerr --check` says whether the owner account is there.
- **Who may request:** everyone with a Jellyfin account (Seerr's page: `http://<name>.local:5055`, sign in with Jellyfin). Jellyfin **admins** are Seerr admins: their requests go straight to Sonarr or Radarr, and they approve everyone else's (Seerr → Requests). Everyone else's requests wait for that approval.
- corner imports new Jellyfin users at each `corner up` and sets admin for Jellyfin admins **when it imports them**; after that, permissions are yours to change in Seerr (Users). Someone who signs in to Seerr before corner imported them gets Seerr's default (request, wait for approval).
- **From the hub:** the same rules apply. The hub asks Seerr as the signed-in person, so a request made in the hub and one made on Seerr's page are the same thing, and both show under Seerr → Requests.
- Seerr's other settings (notifications, quotas, the default permissions after the first run) are left to you.

Steps leave alone what you add by hand: other download clients, indexers, apps, categories and qBittorrent settings corner doesn't set. If you change one corner does set (a seeding limit, a category's folder, the download client), the next `corner up` sets it back: change the setting in `site.toml` instead.

## Indexers (D-027)
The repo ships **no** list of sites. Each install lists the public sites it wants, by **Prowlarr's own name** for them (Prowlarr → Indexers → Add indexer shows every name it knows):
```toml
[modules.downloads]
indexers = ["Site One", "Site Two"]
cloudflare_indexers = ["Site Three"]   # behind Cloudflare: added too, reached through FlareSolverr
```
- corner **adds** them on `corner up` and never removes one: taking a name out of the list leaves the indexer in Prowlarr (delete it there).
- A name Prowlarr doesn't know, or a site that needs an account, stops the `prowlarr` step with a message saying which. Sites that need an account: add them in Prowlarr's own page; corner leaves them alone.
- If a site doesn't answer during `corner up`, the step says so and carries on; the next `corner up` tries again.
- The same site under two names (Prowlarr's display name and its short id) counts once.

## Settings (`[modules.downloads]` in site.toml)
| Key | Default | |
|---|---|---|
| `qbit_port` | 8080 | qBittorrent's page: `http://<name>.local:8080`. qBittorrent listens on the same port inside its container (it refuses requests that name another). |
| `peer_port` | 6881 | Other torrent clients connect here (TCP and UDP). Forward it in the router for faster downloads; corner doesn't (UPnP is off). |
| `prowlarr_port` | 9696 | Prowlarr's page |
| `indexers` | `[]` | See above |
| `cloudflare_indexers` | `[]` | See above |
| `seed_ratio` | `"2.0"` | Stop seeding at this ratio (uploaded ÷ size) … |
| `seed_days` | 7 | … or after this many days … |
| `seed_idle_hours` | 24 | … or after this many hours with nobody downloading from it |
| `max_downloads` | 3 | Downloads at once |
| `max_uploads` | 7 | Torrents seeding at once |
| `max_active` | 10 | Both together |
| `qbit_password` (secret) | made by corner | `.env` (`CORNER_DOWNLOADS__QBIT_PASSWORD`). User `admin`. |
| `seerr_port` | 5055 | Seerr's page |
| `prowlarr_api_key` (secret) | made by corner | `.env`, given to Prowlarr at every start |
| `seerr_api_key` (secret) | made by corner | `.env`, given to Seerr at every start (`API_KEY`) |

## Notes
- **Sign-in:** off to begin with, for Prowlarr and qBittorrent as for Sonarr and Radarr; an admin turns it on or off in the hub (Admin → Sign-in for the download apps, T-046), and `corner up` leaves it alone. Prowlarr's login is what the admin typed. qBittorrent's stays `admin` with corner's password, because Sonarr, Radarr and corner use it too; **Show login** in the hub prints it. Seerr always asks for a login.
- **Paths:** qBittorrent, Sonarr, Radarr and Jellyfin all see the media folder at `/data/media`, so there is no path mapping, and `downloads/` sits on the same disk as `tv/` and `movies/`: an import is a hard link, and a file being seeded takes no extra space.
- **Don't delete from `downloads/` by hand** while torrents are active: qBittorrent and Sonarr/Radarr tidy it up after the seeding limits.
- **A network outage locks the indexers out for hours** (seen on Clarence, 2026-12-09): searches fail, and Prowlarr, Sonarr and Radarr back off every indexer (6 h, then 12 h), so requests made meanwhile find nothing. Once the network is back: Prowlarr → Indexers → **Test All**, then Sonarr and Radarr → Settings → Indexers → **Test All**, then search again.
- **Public sites move domains.** If an indexer stops working, Prowlarr → Indexers → edit → Base URL (Prowlarr updates its definitions, but sometimes a mirror needs choosing).
- **No VPN** (D-028): torrent traffic uses the home IP, as on Clarence. What's downloaded is the install owner's responsibility.
- **qBittorrent locks out** an address after repeated failed sign-ins, for an hour; the `qbittorrent` step says so if it happens.
- **If qBittorrent's password was changed in its page,** `corner up` stops and says so: `docker stop corner-qbittorrent-1`, then `corner up`. corner puts its own back only while qBittorrent is stopped, because a running qBittorrent writes its own settings back over the file.
- **Its own state:** `/srv/corner/apps/downloads/{qbittorrent,prowlarr,seerr}`, backed up with the rest of `apps/`. FlareSolverr keeps none.
- **Images, pinned:** `lscr.io/linuxserver/qbittorrent:5.3.1_v2.1.3-ls495`, `lscr.io/linuxserver/prowlarr:3.1.0.5799-ls173`, `ghcr.io/flaresolverr/flaresolverr:v3.5.2`, `ghcr.io/seerr-team/seerr:v3.5.2`. The apps' own updaters are not used.
