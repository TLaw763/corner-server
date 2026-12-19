# Slice plan: T-024 `series` + `movies` modules (Phase 1, slice 5)

Depends on D-010 (port from Clarence, keep its API paths), D-019 (built-in hub parts), D-020/T-021 (media on the system disk, per-module folders) and D-022 (no root). Four PRs, each with tests and docs, CI green before I ask you to merge.

## After this ships
- Turning on `series` and `movies` in brook's `site.toml`, then `corner up`, starts Sonarr and Radarr, already set up, with no clicking in their screens.
- The hub dock gets **Series** and **Movies**: each shows its Jellyfin library, a search, and a details page.
- Jellyfin gets **Shows** and **Movies** libraries, and Sonarr and Radarr tell Jellyfin when something new lands.
- Downloading anything still waits for T-025: the `downloads` module brings the download client, indexers and Seerr requests.

## PR A: setup steps run by `corner up` (CLI)
- `corner up` runs each module's `[[setup]]` steps after its services are healthy, in dependency order. Steps are idempotent, so running them twice changes nothing. Each prints one line, and a failure stops with the step's own message.
- Secrets made once on first `corner up`: random Sonarr and Radarr API keys, written to the install's `.env` and passed to the apps through their env config, so corner knows them without reading app files. The same way Kuma's password is handled.
- A **Jellyfin API key** for corner and the hub. Recommended: `corner logins set jellyfin` asks once for a Jellyfin admin login, uses it to create a key named "corner", stores only the key in `.env`, and forgets the password. This also unblocks T-032 (re-checking hub sessions).
- Tests: a step runner with fake steps (order, rerun, failure), a fresh Jellyfin container for the key step (lesson: test first runs against fresh containers).

## PR B: `series` module (Sonarr)
- `modules/series`: `module.toml`, compose (linuxserver/sonarr, pinned), folder `/srv/media/tv`, settings (port, quality preset).
- Setup steps: root folder `/data/tv`; quality preset from Clarence (HD-1080p, prefer x264 +100, no Remux); a Jellyfin connection for library refreshes; a Jellyfin **Shows** library on `/data/media/tv`.
- CI: the core job turns `series` on in a throwaway install and checks Sonarr's setup through its API.

## PR C: `movies` module (Radarr)
- The same pattern as B for Radarr: folder `/srv/media/movies`, Clarence's Radarr profiles (x264 preferred, no Remux), a Jellyfin connection and a **Movies** library.

## PR D: hub panels (built in)
- Library panel per module, from Jellyfin through the hub's API key (`/api/library/[kind]`, as on Clarence).
- Search (`/api/search`): Sonarr and Radarr lookup, marked "in your library" where it already is. No Add button yet; requests come with Seerr in T-025, Clarence's path.
- Details page (`/details/[type]/[id]`): poster, overview, seasons or runtime, and where to play it in Jellyfin.
- Posters go through the hub's image proxy (`/api/img/jellyfin/[id]`), so browsers never talk to Jellyfin or the *arrs directly.
- Tests: unit tests on the data mapping, and smoke checks against fake Jellyfin, Sonarr and Radarr APIs (extending `scripts/fake-jellyfin.py`).

## Checks and risks
- Security: the *arr and Jellyfin keys live only in `.env`, never in `hub.json`. The hub reads them from its env. Every panel API needs a session.
- brook's disk: the containers add about 400 MB. Media stays on the system disk (D-020).
- Risk: Sonarr/Radarr API changes between versions. Images are pinned, and CI runs the real images.
- Rollback: turn the module off in `site.toml` and run `corner up`. Its app folder stays in `/srv/corner/apps/` until removed by hand.

## Decisions (approved 2026-12-20: "Start the plan", recommendations taken, D-024, D-025)
1. **Jellyfin API key (D-024):** `corner logins set jellyfin` once (chosen), not you create a key in Jellyfin's Dashboard and paste it with `corner logins set jellyfin-key`.
2. **Add button (D-025):** waits for Seerr in T-025 (chosen, as on Clarence), not adding directly to Sonarr/Radarr now and switch later.

## Out of scope
- Anime profiles and per-show audio (T-026), downloads/indexers/requests (T-025), the in-hub player, "New for you", the activity strip.
