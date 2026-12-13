# Clarence feature inventory (T-002)

> Read-only survey of what Clarence does, taken 2026-12-13 from media-imac at `ede9bfc` (Clarence's `~/media-imac`) plus a live look over `ssh clarence`. Each feature gets the module it moves into (D-010), what other things depend on (API paths, DB tables, host units), and the **household values** that must become settings or presets instead of code. Owner reviews this before T-003.
>
> Module names are the first cut from `architecture.md`; changes here feed T-003.

## 1. Host and hardware

| Feature | Clarence source | Target | Household values | Notes |
|---|---|---|---|---|
| Debian baseline (packages, avahi, Samba, Cockpit, firewall for private ranges, unattended upgrades) | `scripts/phase1-baseline.sh`, `config/smb.conf` | core/host | hostname, Samba share names | idempotent already; keep "no IPs" rule |
| Docker Engine + Compose, `/srv` layout | `scripts/phase2-docker.sh` | core/host | — | |
| Tailscale installed, logged out | docs/01 §7 | core/host | — | owner logs in with own account |
| Wi-Fi to NetworkManager with two profiles | `scripts/wifi-to-nm.sh` | core/host (optional step) | SSIDs | secrets prompted, never stored in repo |
| Screen blanking (`consoleblank=60`) | docs/01 | hardware `imac` | — | |
| Drive-bay fan control (non-Apple SSD in HDD bay) | `scripts/hdd-fan-control.sh`, `setup-fan.sh`, `hdd-fan.service` | hardware `imac-2011` | sensor names, RPM curve | only for iMacs with a swapped SSD |
| Power on after outage (`setpci 0xa4`) | systemd `power-on-after-outage.service` | hardware `imac-2011` (Intel LPC) | PCI address | plug test still pending on Clarence |

## 2. Storage

| Feature | Clarence source | Target | Household values | Notes |
|---|---|---|---|---|
| Media folder tree (tv, movies, anime, downloads, games…) | `scripts/media-tree.sh` | core/storage, extended per module | which folders | each module adds its own folders |
| Two-tier mergerfs pool (SSD + HDD branch), `minfreespace=60G` | `scripts/setup-pool.sh` | core/storage (optional) | paths, min free | single-disk installs skip it |
| Add USB drive (format, label, fstab by UUID, `nofail`, immutable guard) | `scripts/setup-storage.sh` | core/storage | drive label (`monocle`) | destructive: always asks |
| Nightly mover (14 days / 80%→70%) | `scripts/media-mover.py`, `media-mover.{service,timer}` | core/storage | age, thresholds, time | |
| Samba shares | `config/smb.conf` | core/host | share names | |

## 3. Services (compose project `entertainment`, 12 containers)

| Service | Image | Port | Target module | Mounts worth noting |
|---|---|---|---|---|
| jellyfin | linuxserver/jellyfin | 8096 | core | pool as `/data`; Intro Skipper plugin in its data dir |
| homepage | gethomepage/homepage | 3000 | core | config `services/settings/widgets.yaml` (no docker.sock) |
| uptime-kuma | louislam/uptime-kuma:2 | 3001 | core | monitors added via DB copy (no API) |
| hub | clarence-corner:local | 3080 | core (+ module code) | `/data` hub.db, `/games:ro`, reconnect request dir |
| sonarr | linuxserver/sonarr | 8989 | `series` (+ `anime` profiles) | |
| radarr | linuxserver/radarr | 7878 | `movies` | |
| qbittorrent | linuxserver/qbittorrent | 8080, 6881 | `downloads` | games downloads on HDD branch |
| prowlarr | linuxserver/prowlarr | 9696 | `downloads` | |
| flaresolverr | flaresolverr | — | `downloads` | |
| seerr | seerr-team/seerr | 5055 | `downloads` (requests) | |
| gamarr | jeremiahm37/gamarr | 5001 | `games-search` | HDD branch only (hardlinks) |
| ps3netsrv | xakep666/ps3netsrv-go | 38008 | `games-ps3` | read-only PS3 folder, whitelisted PS3 address |

Optional and commented out today: gluetun VPN for qBittorrent → `downloads` setting (off by default).

## 4. App configuration done by hand (biggest install friction)

These were set in each app's UI or by API calls during setup (docs/03, 11, 13). A new install needs all of them, so each module's `setup/` automates them, and they are the main material for shareable **config presets** (see D-015).

| Setting | Where | Target | Clarence value |
|---|---|---|---|
| Root folders, download client, categories | Sonarr/Radarr | `series`/`movies` | `/data/tv`, `/data/movies`, `/data/anime` |
| Quality: prefer x264 (+100 CF), no Remux | Sonarr profile HD-1080p, Radarr profiles 4+6 | `series`/`movies` | preset |
| Anime: separate client (tag `anime`, prio 1), profiles 7–9 (English dub / Japanese / dual), CFs "Audio: …" | Sonarr | `anime` | preset; per-show choice |
| Seerr: servers, default profiles, anime profile 7, admin auto-approve | Seerr settings | `downloads` | |
| Indexers + FlareSolverr proxy tag | Prowlarr | `downloads` | public list; **private indexers/logins never in presets** |
| Seeding limits (ratio 2 / 7 d / 24 h idle; games 1.5 / 30 d), queue sizes, auto TMM | qBittorrent | `downloads`, `games-search` | preset |
| Libraries Shows/Anime/Movies, scan interval (1 h temporary), audio language `eng` | Jellyfin | core / `series` / `anime` | |
| Intro Skipper plugin, tuned for slow CPU, skip buttons | Jellyfin | `skip-intro` (new, optional) | CPU-dependent preset |
| Connections Sonarr/Radarr → Jellyfin | *arr | `series`/`movies` | |
| EU/PAL region release profile; region checker | Gamarr, `scripts/check-game-regions.py` | `games-search` | region (EU/PAL) |
| Homepage tiles and widgets, Kuma monitors | Homepage, Kuma | core, each module adds its own | |

## 5. Hub (Clarence Corner): pages and API

### Core (every install)
| Feature | Pages / components | API paths | DB tables | Libraries |
|---|---|---|---|---|
| Login with Jellyfin account, sessions | `/login`, `SignOutButton` | `/api/auth/login`, `/logout`, `/me` | `sessions` | `auth`, `jellyfin`, `seerr` |
| Shell: top bar, clock, dock, 7-panel deck | `AppShell`, `HubDeck`, `Clock` | — | — | `deckData` |
| Panoramic backdrop + Light/Balanced/Dark moods | `PanoramicBackdrop`, `ThemeToggle` | — | — | `landscape/*`, `theme/tokens` |
| Admin page | `/admin` | — | — | |
| Health | — | `/api/health` | — | |
| Image proxy (Jellyfin) | — | `/api/img/jellyfin/[id]` | — | |

### Media (`series`, `movies`, `anime`, `downloads`)
| Feature | Pages / components | API paths | DB tables | Libraries |
|---|---|---|---|---|
| Library panels per kind | `/library/[kind]` | `/api/library/[kind]` | — | `jellyfin`, `deckData` |
| Search (type filter All/Movies/TV/Anime/Games) | `/search`, `SearchClient` | `/api/search` | — | `seerr`, `arr`, `jellyfin` |
| Details + request | `/details/[type]/[id]`, `DetailsClient` | `/api/details/[type]/[id]`, `/api/request` | — | `seerr`, `arr`, `qbit` |
| Activity / downloads strip (incl. Gamarr jobs) | `/activity`, `ActivityClient`, `DownloadsStrip` | `/api/activity` | `user_state` | `activity`, `qbit`, `arr` |
| New for you (new seasons of watched shows) | `NewForYouSection` | `/api/new-for-you/dismiss` | `dismissed_suggestions` | `newForYou` |
| In-hub player (HLS proxy, progress, skip intro/credits) | `/watch/[itemId]`, `VideoPlayer` | `/api/watch/[itemId]/hls/…`, `/progress`, `/segments` | — | `jellyfin` |
| Anime detection (TMDB genre 16 + `ja`, or path `/anime/`) | — | — | — | `text`, `arr` |

### Theme (`jellyfin-theme`)
| Feature | Pages / components | API paths | DB tables | Libraries |
|---|---|---|---|---|
| Hub theme pushed into Jellyfin custom CSS, mood scheduler (boot + every 5 min) | `AdminJellyfinThemeClient` | `/api/theme/jellyfin` | `jellyfin_theme` | `theme/jellyfinCss`, `backdropData`, `fontData`, `jellyfinThemeSync` |

### Games (`games-search`, `games-wii`, `games-ps3`, `games-switch`)
| Feature | Pages / components | API paths | DB tables | Libraries |
|---|---|---|---|---|
| Game search + queue via Gamarr (torrent-only by default, title-regex console match) | `SearchClient` (Games mode) | `/api/games/search`, `/api/games/queue` | — | `gamarr`, `gameTypes` |
| Game library viewer (Wii/GC/PS3 disc IDs, sizes, region, art) | `GameLibrarySection`, `/consoles/[slug]` | `/api/games/library/[console]`, `/api/img/game` | `game_stats` | `gameLibrary`, `gameCovers` (GameTDB) |
| PS3 power state, auto-HEN, controller check | HubDeck PS3 panel | via `/api/tv/action` | — | `ps3` |
| Switch panel (HDMI switch only) | HubDeck | via `/api/tv/action` | — | |

### TV and devices (`tv-samsung`, `launcher-android-tv`)
| Feature | Pages / components | API paths | DB tables | Libraries |
|---|---|---|---|---|
| Samsung LAN control: pair, power, open Jellyfin, HDMI switch, keys | `AdminTvClient`, `TvActionButton` | `/api/tv/status`, `/api/tv/action` | `tv_config` | `tv` |
| Button redirect worker (www → Jellyfin, Netflix/Prime → HDMI) | Admin toggles | — | `tv_config.redirect_*` | `tvWorker` (started in `instrumentation.ts`) |
| Auto reconnect TV / box after router reshuffle | — | request file → `clarence-reconnect.path` | — | `tvAutoReconnect`, `scripts/reconnect-tv.py` |
| Android TV box launcher (ribbon, app picker, HDMI tiles) | `android-tv-app/` (APK, ADB deploy) | `/api/tv/launcher` (token) | `tv_config.launcher_token`, `box_host` | `tv` (runs `adb` from the hub container) |
| Tizen silent HDMI relay app | `tv-app/` (signed with owner's Samsung certs) | `/api/tv/relay` | — | `tv` |
| Play on TV / device handoff | planned, docs/09 §13 | — | — | not built |

**Device-facing paths that must keep working unchanged (D-010):** `/api/tv/launcher`, `/api/tv/relay` (called by the Android launcher and the Tizen relay).

## 6. Console extras

| Feature | Clarence source | Target | Notes |
|---|---|---|---|
| PS3 direct Ethernet link (static pair on the wired NIC) | `scripts/setup-ps3-direct-link.sh`, `ps3-direct-link.service` | `games-ps3` | NIC name and addresses become settings |
| SingStar backup, library builder, FTP sync | `scripts/*singstar*.py` | `games-ps3` sub-feature `singstar` (optional) | own-content only |
| Wii USB drive prep (FAT32 32 KB) | `scripts/setup-wii-drive.sh` | `games-wii` | destructive: asks |
| Region checker | `scripts/check-game-regions.py` | `games-search` | |

## 7. Household values found in hub code (become settings or presets)

Counted with grep in `hub/src` at `ede9bfc`:
- Product name "Clarence Corner" (≈20 places: layout, login, error, theme CSS, Jellyfin server name) → `site.name`.
- `clarence.local` (admin page ×9, `env.ts`) → `site.hostname`.
- HDMI numbers: HDMI 1 TV box, HDMI 2 Wii, HDMI 3 PS3 (≈20 places in `tv.ts`, `tvWorker.ts`, `HubDeck.tsx`, API routes) → `tv-samsung.inputs` map.
- Device names: Skyworth Leap-S1, 8BitDo (≈13 places) → device profile settings.
- PS3 address `192.168.2.2` (`env.ts`) → `games-ps3.host`.
- Drive label `monocle` (game library) → storage setting.
- Samsung Jellyfin app id `3202007021208`, launcher package `com.clarence.launcher` → device profile; package name becomes per-install or generic.
- Dock order `Series · Movies · Anime · Home · Wii · PS3 · Switch` → built from enabled modules + `site.toml` order.

## 8. Personalisation found (candidates for shareable packs, D-015)

| Kind | Today on Clarence | Shape as a pack |
|---|---|---|
| Hub theme | `theme/tokens.ts` (colours, radii, font), 5-plane canyon backdrop, 3 moods | tokens file + backdrop layers + font; preview image |
| Jellyfin theme | generated from hub tokens (`jellyfinCss.ts`) | derived from the hub theme pack, no separate pack |
| Device setup | TV model, HDMI map, button redirects, TV box, consoles, controllers | device profile: which modules + their settings, no addresses or tokens |
| App presets | quality profiles, anime audio profiles, seeding limits, region policy, public indexer list | per-module settings packs |
| Launcher layout | Android TV ribbon order and tiles | launcher layout pack |
| Dashboard layout | Homepage tiles, Kuma monitors | generated per module (probably not worth a pack) |

## 9. Not moving / out of scope
- PS2 (paused on Clarence), the TV button test script (one-off), Clarence-specific runbooks in PROJECT_STATUS, backups (`*.bak-*`), Wi-Fi SSIDs, Vimm/Turnstile workarounds (never bypassed).

## 10. Gaps and risks found
- **No automated app config**: every item in §4 was set by hand or one-off API calls. Automating it is most of Phase 1's work.
- **DB migrations** are ad-hoc `ALTER TABLE` in `db.ts`; corner-server needs numbered migrations per module that accept Clarence's current schema as the start.
- **Hub ↔ host bridges** (reconnect request file, adb inside the hub container) need one shared, safe pattern; the Update button (D-013) uses the same bridge.
- **Device apps** are signed with the owner's own Samsung certificate and an ADB key: they stay per household; CI can build unsigned artifacts only.
- **Clarence keeps moving**: 3 commits on 2026-12-13 alone (PS3 HDMI-CEC wake, auto-HEN, fan). The inventory needs a refresh right before each module is ported.
