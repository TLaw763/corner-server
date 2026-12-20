# Gotchas

Traps hit once, written down so they aren't hit twice: build quirks, API surprises, tool behaviour, things that look right but aren't. The assistant adds an entry whenever something cost more than about 15 minutes, or would have caused a wrong "it works" claim.

Format: **symptom** → cause → fix or how to avoid. Add the date and versions where relevant.

---

- **CI Docker job fails before building with `429 Too Many Requests` from auth.docker.io** (2026-12-16, GitHub-hosted runner) → shared runner IPs hit Docker Hub's anonymous pull limit; `setup-buildx-action` pulls `moby/buildkit` from Docker Hub → don't use setup-buildx (the runner's built-in builder is enough) and pull base images from `public.ecr.aws/docker/library/…` in CI (`NODE_IMAGE` build arg).
- **Podman on the Fedora laptop: container gets `EACCES` reading a bind mount** (2026-12-16, Podman 6.2.1) → SELinux labels → mount with `:z` (`scripts/ci-image-check.sh` does it for podman). Podman also drops `HEALTHCHECK` unless built with `--format docker`.
- **Test script passes or fails against an old build; a hub is still listening after the script ended** (2026-12-17, bash 5) → the EXIT trap's cleanup called a function ending in a false `[[ -n $x ]] && …`; under `set -e` that made the trap stop before killing the hub, and the next run's health wait found the old one → in cleanup functions use plain `if` blocks, and make scripts refuse to start if their ports already answer (`scripts/ci-plugin-proxy.sh`).
- **Proxying with Node fetch: `fetch failed` on uploads over ~1 MB** (2026-12-17, Node 22.23) → curl sends `Expect: 100-continue` and undici refuses that header → drop `Expect` before forwarding.
- **CI image build fails with `429 Too Many Requests` from public.ecr.aws** (2026-12-17, PR #8 core job) → the AWS mirror rate-limits anonymous pulls too when several jobs pull at once → the core job's build retries three times, a minute apart; add the same to other jobs if they hit it.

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
