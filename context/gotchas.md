# Gotchas

Traps hit once, written down so they aren't hit twice: build quirks, API surprises, tool behaviour, things that look right but aren't. The assistant adds an entry whenever something cost more than about 15 minutes, or would have caused a wrong "it works" claim.

Format: **symptom** → cause → fix or how to avoid. Add the date and versions where relevant.

---

- **CI Docker job fails before building with `429 Too Many Requests` from auth.docker.io** (2026-12-16, GitHub-hosted runner) → shared runner IPs hit Docker Hub's anonymous pull limit; `setup-buildx-action` pulls `moby/buildkit` from Docker Hub → don't use setup-buildx (the runner's built-in builder is enough) and pull base images from `public.ecr.aws/docker/library/…` in CI (`NODE_IMAGE` build arg).
- **Podman on the Fedora laptop: container gets `EACCES` reading a bind mount** (2026-12-16, Podman 6.2.1) → SELinux labels → mount with `:z` (`scripts/ci-image-check.sh` does it for podman). Podman also drops `HEALTHCHECK` unless built with `--format docker`.
- **Test script passes or fails against an old build; a hub is still listening after the script ended** (2026-12-17, bash 5) → the EXIT trap's cleanup called a function ending in a false `[[ -n $x ]] && …`; under `set -e` that made the trap stop before killing the hub, and the next run's health wait found the old one → in cleanup functions use plain `if` blocks, and make scripts refuse to start if their ports already answer (`scripts/ci-plugin-proxy.sh`).
- **Proxying with Node fetch: `fetch failed` on uploads over ~1 MB** (2026-12-17, Node 22.23) → curl sends `Expect: 100-continue` and undici refuses that header → drop `Expect` before forwarding.
- **CI image build fails with `429 Too Many Requests` from public.ecr.aws** (2026-12-17, PR #8 core job) → the AWS mirror rate-limits anonymous pulls too when several jobs pull at once → the core job's build retries three times, a minute apart; add the same to other jobs if they hit it. On 2026-12-25 (PR #35) all three tries failed; the next push's run got through.
- **Radarr answers a passed `downloadclient/test` with 204, Sonarr with 200** (7.0.3, 4.0.20; 2026-12-25, PR #35) → a check that only took 200 failed although Radarr was fine → treat any answer that isn't an HTTP error as passed.

- **`ssh brook corner …` says command not found** (2026-12-17, Debian 13) → a command sent over ssh runs a non-login shell, and Debian adds `~/.local/bin` to PATH only in `~/.profile` (login shells) → docs call `.local/bin/corner` (relative to home); after an interactive `ssh brook`, plain `corner` works.

<!-- Example:
- **Tests pass locally but fail in CI with a timezone mismatch** (2026-11-20, Node 24) → the local machine runs SAST, CI runs UTC → set `TZ=UTC` in the test script so both agree.
-->
- **Test script hangs forever after starting requests in the background** (2026-12-19, bash 5, `scripts/ci-hub-smoke.sh`) → a bare `wait` waits for *every* background job, including the hub and fake Jellyfin servers the script started → collect the pids (`pids+=($!)`) and `wait "${pids[@]}"`; run new checks under `timeout` the first time.
- **Uptime Kuma ignores a socket.io message sent right after connecting** (2026-12-19, Kuma 2.5.13, T-033) → Kuma attaches its handlers only after `await sendInfo(socket)` on each new connection, so an early `emit` is dropped with no error (worked on brook by luck of timing, failed on a fresh CI Kuma) → wait for Kuma's `info` event before emitting (`cli/corner/kuma.py`). Reproduce with `podman run ghcr.io/louislam/uptime-kuma:2.5.13`.
- **lscr.io tags (2026-12-20):** the newest listed tags of linuxserver/sonarr were 5.0 *development* builds and one had no image (`manifest unknown`). Pin from the `latest` image's version label (`podman image inspect … org.opencontainers.image.version`).
- **Rootless Podman tests of *arr apps:** PUID maps to a subuid, so a host folder isn't writable inside (`chmod 777` a scratch folder for tests); two containers sharing a folder need `:z`, not `:Z` (each `:Z` relabels it private). Docker on brook has neither problem.
- **Sonarr API:** saved connection keys come back as `********` (compare by testing with `POST /notification/test`, not by value); `?forceSave=true` still runs the connection test; new custom formats join every profile at score 0; keyless API calls get 401 even with `DisabledForLocalAddresses` (that only skips the web sign-in).


## Radarr differs from Sonarr (2026-12-20, T-024 C)
- Radarr 7's stock `HD-1080p` (and `HD - 720p/1080p`) **allow Remux-1080p**; Sonarr's don't. Turn it off explicitly.
- Radarr's MediaBrowser connection has no `onImportComplete`; delete events are `onMovieDelete`, `onMovieFileDelete`, `onMovieFileDeleteForUpgrade`. Check with `/api/v3/notification/schema`.
- Testing in rootless Podman: two containers sharing one media folder need `:z` (shared), not `:Z`, or the second relabel locks the first out (Jellyfin then answers 400 "path does not exist").

## Hub shell rows, CI image pulls (2026-12-20, T-024 D)
- The hub shell is a grid `auto auto 1fr auto` (top bar, dock, deck, footer). A page without a dock pushed the footer into the `1fr` row, so on brook it showed as a tall "core 0.1.0" block. The footer is now pinned with `grid-row: -2 / -1`; a new page in the shell needs nothing extra. Fixed in #24.
- The core-services CI job can fail on an image pull with `error from registry: retry-after: …, allowed: 44000/minute`. That's the registry limiting CI, not the change: `gh run rerun <id> --failed`.
- Seeing a signed-in hub page without a real login: run the released image in Podman (`--network host`) with brook's `hub.json` (no secrets in it) and `scripts/fake-jellyfin.py`, then sign in as `ci` / `ci-pass`.

## qBittorrent and Prowlarr (2026-12-20, T-025)
- **qBittorrent refuses API calls when the Host header names another port** (5.3.1, "Invalid Host header, port mismatch" in its own log; the client only sees 401 on login). Publishing `8080` as another host port breaks every call from the host. → qBittorrent listens inside on the published port (`WEBUI_PORT` = `qbit_port`, `P:P`), and Sonarr/Radarr reach `qbittorrent:<qbit_port>`.
- **qBittorrent 5.x answers login with 204 (ok) / 401 (wrong password)**, not 200 "Ok." / "Fails." as older versions did; 403 means the address is banned after failed sign-ins (an hour).
- **A banned address is refused even with the right password** (CI, 2026-12-24, T-042): after a restore onto a new disk, Sonarr and Radarr start with the old password, try it more than five times and are locked out before corner can give them the new one; saving it then fails with "Authentication Failure". Bans are only in qBittorrent's memory. → the `download-client` step restarts qBittorrent once through its API and saves again (`dk.save_client`).
- **qBittorrent 5.3 moves the login on first start**: `[Preferences] WebUI\Password_PBKDF2` becomes `[WebUI] Password_PBKDF2` (MigrationVersion 12). Read and write both, or a second `corner up` writes a duplicate.
- **Its API needs a sign-in even from inside the container**, so the healthcheck fetches the sign-in page (`/`), not `/api/v2/app/version` (403).
- **Prowlarr tests an indexer before saving it, and `?forceSave=true` still fails** when the test search fails; archive.org's test search timed out from here while the site answered in 1 s. CI therefore uses a test-only Cardigann definition (`scripts/fixtures/prowlarr-corner-ci.yml`) read from `<prowlarr config>/Definitions/Custom/` at start: JSON rows must be an array (else "Error Parsing Rows Selector"), so it parses Prowlarr's own HTML sign-in page.
- **Radarr refuses a synced indexer whose test returns no movie-category results** ("Query successful, but no results in the configured categories"); Sonarr likewise for TV. The test definition's category echoes `.Categories`. Prowlarr resync on demand: `POST /api/v1/command {"name":"ApplicationIndexerSync"}`.
- **`podman exec ctr sh -c 'cat > f' <<EOF` writes an empty file**: without `-i` stdin isn't passed. Use `podman cp`.
- **Prowlarr drops indexers over time** (EZTV, seen 2026-12-29 on 3.1.0): one already added stays listed but `/api/v1/health` says `IndexerNoDefinitionCheck` and it no longer works, and `/api/v1/indexer/schema` lacks it, so corner's `downloads/prowlarr` step fails on the name (T-060).
- **Sonarr, Radarr and Prowlarr won't save "no login at home" without a host list** (4.0.20, 7.0.3, 3.1.0; read in their source): `PUT config/host` with `authenticationRequired` other than `enabled` needs `allowedHosts`, and refuses `*`. A real list would block visits by IP or Tailscale name after a restart. → `…__SERVER__ALLOWEDHOSTS: "*"` in compose wins over whatever is saved, and the hub sends `localhost` to pass the check. An older release without that line would obey the saved `localhost` and refuse everyone: clear it first ([T-046 plan](../docs/phases/T-046-sign-in-plan.md), Rollback). `…__AUTH__REQUIRED` must stay out of compose: it would win over the hub's change too.
- **qBittorrent rewrites its settings file with its own mode** (brook, 2026-12-20: `qBittorrent.conf` 644 after first start, although corner wrote it 600). It holds only a salted PBKDF2 hash, not the password; the folder `/srv/corner/apps` is the place to restrict if that matters.

## Seerr (2026-12-20, T-025 B, v3.5.2)
- **Seerr takes its API key from the `API_KEY` environment variable** (overrides settings.json), so corner makes it like Sonarr's. The key answers **403 until Seerr has its owner account**; `POST /api/v1/auth/jellyfin` with a Jellyfin admin login and `hostname/port/serverType: 2` makes it, after which the key acts as the owner.
- **Seerr saves Sonarr/Radarr server settings as sent, unvalidated**: send every field its requests read (`activeProfileId`, `activeDirectory`, `activeAnime*`, `seriesType`, `animeSeriesType`, `enableSeasonFolders`, `monitorNewItems`, `minimumAvailability`, `tags`, `preventSearch`, `tagRequests`, `isDefault`, `is4k`).
- **A request fails in Radarr with 400 if Radarr lacks the root folder** (Seerr logs "Failed to add movie … might happen if the movie already exists" and marks it FAILED); `POST /api/v1/request/<id>/retry` resends it. In a bare test Radarr, add the root folder first (the movies module's step does on real installs).
- **Sonarr's lookup has no TMDB id for some shows and says `tmdbId: 0`** (brook, 2026-12-29: 20 of 120 anime results, such as Katekyo Hitman Reborn!), and its `tmdb:<id>` lookup then finds nothing. Seerr translates: `GET /api/v1/search?query=tvdb%3A<id>` one way, `externalIds.tvdbId` of `/api/v1/tv/<id>` the other. Seerr answers **500** "Unable to retrieve series.", not 404, for a TMDB id that doesn't exist, and most likely the same when TMDB is down, so don't read it as "no such show".
- `X-Api-User: <seerr user id>` with the API key acts as that user: requests get that user's auto-approve or wait; approving is `POST /api/v1/request/<id>/approve` as an admin. Permission bits: ADMIN 2, REQUEST 32, AUTO_APPROVE 128 (movie 256, TV 512); Seerr's default for new users is 32.
- **Seerr refuses a repeat request in its own words** (`409 "Request for this media already exists."` for a movie, `"No seasons available to request"` for seasons already asked), so the hub shows `message` as is. Its user list has `jellyfinUserId` without dashes; `POST /user/import-from-jellyfin` returns the created users (201).

- **Updating a server needs the id in the address only** (2026-12-21): `PUT /settings/sonarr/<id>` with `id` in the body answers 400 `request/body/id is read-only`. Making one works either way, so fresh-install tests miss it.
- **`POST /settings/sonarr/test` answers profiles and tags from Seerr's cache**: ones made moments ago are missing. Ask Sonarr itself.

## Hub pages (2026-12-20, T-025 C)
- **React puts `<!-- -->` between adjacent text pieces** in server HTML (`{a} · {b}` renders `a<!-- --> · <!-- -->b`), so smoke checks on such text never match. Render one template string (``{`${a} · ${b}`}``) when a check reads the text; apostrophes come out as `&#x27;`.
- **bash 5.2: `&` in a `${var//pattern/replacement}` replacement means the matched text** (`patsub_replacement`), so `${p//%26/&}` leaves `%26`. Write URLs with `&` literally in single quotes.

## Local hub runs (2026-12-20, T-035)
- **The standalone hub renames its process to `next-server (v16.x)`**, so `pgrep -f server.js` or grepping `ps` for `server.js` finds nothing while the hub still holds its port. Find it by port (`ss -ltnp | grep 3181`), then stop its process group (`kill -- -<pgid>`) and check the port is free.
- **Jellyfin in Podman answers on `127.0.0.1`, not `localhost`**: curl to `localhost:<port>` got a reset (IPv6 first). Fedora's ffmpeg has no libx264; make test videos with `-c:v libvpx-vp9` (or `mpeg4`). Jellyfin has a minimum length for resuming (`MinResumeDurationSeconds`, 300 s by default), so the T-035 test videos were 400 s long.

## Jellyfin and first media (2026-12-20, T-037)
- **Libraries made with `POST /Library/VirtualFolders` and only `PathInfos` get `EnableInternetProviders: false` and `EnableRealtimeMonitor: false`** (C# defaults; the web UI sends them on). Change with `POST /Library/VirtualFolders/LibraryOptions` `{Id: <ItemId>, LibraryOptions: <full object>}`.
- **An unfinished Jellyfin wizard (`StartupWizardCompleted: false` in `/System/Info/Public`) still lets people sign in and the API work, but item refreshes are queued and never run** (`DateLastRefreshed` stays empty), and the `/Startup/*` pages answer without sign-in. Finishing the wizard made brook's refreshes run at once.
- **A container keeps the DNS servers it was created with.** brook's `/etc/resolv.conf` changed on 2026-12-19 13:04 SAST (to the router, `192.168.10.1`); containers created before it (Jellyfin, Homepage) couldn't resolve any name until recreated (`docker compose … up -d --force-recreate jellyfin homepage`). Check with `docker exec <c> grep ExtServers /etc/resolv.conf`.
- **After a reboot, Docker can start before Wi-Fi has its DNS server, and every container gets `ExtServers: [host(127.0.0.1) host(::1)]`** (brook, 2026-12-23 17:08 SAST: Docker up 17:09:04, `/etc/resolv.conf` written 17:09:08; `network-online.target` was already reached). Signs: Seerr `unhealthy` with `EAI_AGAIN`, indexers disabled, RSS syncs find 0. Fix now: `cd /srv/corner && docker compose --env-file corner.env -f compose.generated.yml up -d --force-recreate --wait`. Prevention: `setup.sh docker-dns` (`core/host/wait-for-dns.sh`), on brook since 2026-12-23 18:28 but not through a reboot yet (T-055). Since then Tailscale writes brook's `/etc/resolv.conf`, so a container created now gets `100.100.100.100`: that works while Tailscale is connected (checked in the hub, 2026-12-27).
- **Before those were fixed, Radarr's `POST /Library/Media/Updated` (204) didn't add the new film**; a full scan (`POST /Library/Refresh`) did. Which of the causes above was behind it isn't proven yet (T-037).

## Backups (2026-12-24, T-042)
- **A cut-off `.tar.gz` can look fine to Python's `tarfile`**: it stops at tar's end mark and never reads gzip's checksum behind it. After the last member, read `tar.fileobj` to its end (`backup.read_archive`).
- **Unit tests of `corner up` wrote a systemd timer into the real account** on a machine where that user has lingering on. `TempTree` now points `nightly.LINGER` and `nightly.user_units` at its temp folder; a test that doesn't use `TempTree` must do the same.
- **"hub didn't start" from the smoke scripts although its log says Ready** (imac-server): the firewall refuses that port to `dev`. Use the ports in `context/environment.md`.
