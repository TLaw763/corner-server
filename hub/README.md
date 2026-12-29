# Hub

The web app of a corner-server install (T-005). Next.js 16 + React 19 + TypeScript, the same stack as Clarence's hub (D-001, D-010).

It reads `hub.json` (written by `corner render`, see `cli/README.md`) from `HUB_CONFIG` (default `/data/hub.json`) and shows each enabled module that has a hub part in the dock (in `site.toml` order, from `site.dock`): a glass bar fixed to the bottom of the screen, as on Clarence, icon over label, on the home page and details pages (`src/app/dock.tsx`); the deck shows the chosen module's panels (`/?m=<id>`, else Home, else the first). **Home** (T-035, D-031) is the core's own dock item, in the middle of the dock as on Clarence (with an odd count, one more module on its left), and the page the hub opens on. It shows the signed-in person's **Continue watching**, **Next up** and **Recently added** from Jellyfin (`src/core/home.ts`: `/UserItems/Resume`, `/Shows/NextUp`, `/Items/Latest`, 12 each, asked as that person with the hub's key; one more `/Items?ids=` call finds the shows' TMDB ids so episode cards open the show's page), when `series` or `movies` is on; then sections modules add with `HubModule.home` (`downloads`: **Downloading now**, the first 4 with a link to all, and **Your requests**, the person's own 6 latest from Seerr's `GET /request?requestedBy=`, found by Jellyfin id and never made from Home). A section with nothing in it is left out (on Home, a section whose render answers `null` is dropped, heading and all; other pages always show their panels); with none, Home says so in one line. If Jellyfin can't be asked, Home says it once. Cards open the hub's details page when the TMDB id is known, otherwise Jellyfin; **Resume**/**Play** opens the item in Jellyfin (no player in the hub yet). The id `home` is reserved: `corner module install` refuses it and the dock ignores a module that has it. Top bar: site name (links home), clock, each person's light/dark/auto switch (cookie `corner_mode`), an Admin link for Jellyfin admins, who's signed in. `/admin` (admins only; others get a 404, visitors the sign-in page) shows the core version, the hub image version (`CORNER_IMAGE_VERSION`, baked in at build; `dev` outside an image), the site name and host (`site.hostname` in `hub.json`), and every module with its state: built in, plugin, on (no hub part), missing from this hub, or off (compiled in, not turned on). The states come from `adminView` in `src/core/admin.ts`. Its Backups section (T-042, `src/core/backups.ts`) reads `backups.json`, which corner writes next to `hub.json`: when the last backup was made, its size, how many are kept, and what needs a look. It is left out when that file isn't there. Its Themes section (T-023 step 3) picks the install's theme, copies any theme into an editor with a live preview, imports theme files and exports any theme. Custom themes and the active theme's id live in the hub database (`themes` and `settings`, migration core/2); `src/core/theme-store.ts` checks every stored theme again with `parseTheme` when it reads it. Admin API (Jellyfin admins; changes only as JSON from the hub's own pages): `GET`/`POST /api/admin/themes`, `GET` (export file)/`PUT`/`DELETE /api/admin/themes/<id>`, `PUT /api/admin/theme` `{"id": …}` to pick one. Built-in themes can't be changed or deleted; deleting the active theme goes back to `corner`. Built in: `corner` (default) and `Clarence` (T-023 step 4). A theme may name a built-in **backdrop** (`"backdrop": "canyon"`) and a glass `blur`. Backdrops (`src/core/backdrops.ts`) are pictures in `public/backdrops/<id>/<mood>.webp`, one per mood (part of the day), each with light or dark colours. The layout sets `<html data-backdrop data-mood>` (server clock first, then `mood-clock.tsx` every minute and on a mode switch); `theme.css` has a block per mood. Light and Dark pick the backdrop's own mood (canyon: morning, night). No uploads (D-023). `npm -w hub run build` copies `public/` and `.next/static` into the standalone output (`scripts/copy-standalone-assets.mjs`), so a local run serves what the image serves. Module APIs answer under `/api/m/<module>/<path>`; a module that is off, or a path it doesn't declare, gets a JSON 404 (405 for a wrong method). `GET /api/health` returns the core version and active modules (503 without a usable `hub.json`). `hub.json` is re-read when it changes; no restart needed.

## Media: series and movies (T-024)

`src/core/media.ts` holds every call to Jellyfin, Sonarr and Radarr for the `series` and `movies` modules; `src/app/media.tsx` draws them. Keys come from the hub's env, set by `core/compose.yml` from the install's `.env`, and never from `hub.json`: `JELLYFIN_API_KEY` (D-024), `SONARR_API_KEY` and `RADARR_API_KEY`. `SONARR_URL` and `RADARR_URL` default to the compose services (`http://sonarr:8989`, `http://radarr:7878`). A missing or refused key makes the panel say which command to run. Everything needs a session, and only works for a module that is turned on (404 otherwise). `anime` (T-026) is Sonarr's too: its library is what Jellyfin has under `/data/media/anime/` (Series then leaves that out), its search keeps only what `isAnime` recognises. Paths are Clarence's (D-010):

| Path | What |
|---|---|
| `GET /api/library/<series\|movies\|anime>` | `{kind, items}`: the person's Jellyfin library of that kind (Jellyfin applies their access). 503 without a Jellyfin key, 502 if a service fails. |
| `GET /api/search?q=…[&kind=…]` | `{q, series?, movies?, anime?, errors?}`: Sonarr's and Radarr's lookups (20 at most each), with `inLibrary` and `jellyfinId` for what's already there. Adding is a request through Seerr (below). |
| `GET /api/img/jellyfin/<id>[?type=Primary\|Backdrop\|Thumb&maxWidth=…]` | An item's picture through the hub's key: only 32-hex ids, image types only, 10 MB at most, `private` cache for an hour. |
| `/details/<tv\|movie>/<TMDB id>` | Poster, facts, overview, and either **Play in Jellyfin** (on the host the browser used, Jellyfin's port from `hub.json`) or "not in your library"; with `downloads` on, its status and a Request form (below). |

**Trust:** the keys sit in the hub's process env, so every built-in module's code can read them. Built-in modules come only from this repo and are reviewed like the hub itself (D-002); code nobody here reviewed runs as a plugin in its own container (D-019), which never gets them.

Built-in panels get these as `media` in their props (`MediaViews` in `src/core/module.ts`): `media.library(kind)` and `media.search(kind)`. The search box is a plain form (`/?m=<module>&q=…`), so it works without JavaScript. Posters of search results come straight from TMDB or TheTVDB (https only); library posters come through the hub.

## Requests and downloads (T-025)

With the `downloads` module on, `src/core/requests.ts` asks Seerr for shows and movies, and reads Sonarr's and Radarr's queues and import history. Seerr's key is `SEERR_API_KEY` in the hub's env (`core/compose.yml`, from `CORNER_DOWNLOADS__SEERR_API_KEY`), never `hub.json`; `SEERR_URL` defaults to `http://seerr:5055`. A request goes to Seerr **as the signed-in person** (`X-Api-User`): their Seerr user is found by Jellyfin id, and imported on their first request if `corner up` hasn't yet (a Jellyfin admin becomes a Seerr admin). So Seerr decides: an admin's request goes straight to Sonarr or Radarr, anyone else's waits for an admin (D-030).

| Path | What |
|---|---|
| `POST /api/request` | From the hub's own pages only (403 otherwise), signed in (401). A plain form (`type`, `id`, `season` repeated or `all`, `back`) is answered with a 303 back to `back` (a path on the hub) with `?req=<code>` (`requested`, `waiting`, `exists`, `forbidden`, `seasons`, `account`, `refused`, `unavailable`, `setup`, `audio-usual`), which the search and details pages turn into fixed words (`OUTCOMES` in `requests.ts`), so a link can't put its own text on a page; JSON `{type, id, seasons?: number[] \| "all", audio?}` gets `{ok, status, audioKept}`, or 409 with Seerr's own words, 503 when Seerr isn't set up. 400 for a bad type, id or season; 404 without `downloads` or the matching media module. |
| `POST /api/audio` | Jellyfin admins only (403), from the hub's own pages: a form with `id` (TMDB), `audio` (`japanese`, `dub`, `dual`, `any`) and an optional `search`. Puts an anime Sonarr already has on that profile; `search` also looks for replacements now. 303 back to the show with `?req=audio-…`. 404 without the `anime` module. |
| `GET /api/activity` | `{downloading, stuck, arrived, problems}`: Sonarr's and Radarr's queues (title, episode, %, time left, state) and the last 12 imports. Read-only: pausing and deleting stay in qBittorrent's page. Stuck ones, and finished ones that weren't taken in, are in `stuck`, not in `downloading` (T-059). |

**Still looking** (T-040, `src/core/looking.ts`): Downloads lists what Sonarr and Radarr want but haven't found (`/api/v3/wanted/missing`, minus the queue): how many episodes, when it was last searched for, or that a movie isn't out yet. A title's details page says the same about itself. When every indexer is paused or switched off (the apps' own `/api/v3/health`), both say searching isn't working and what an admin can do; one paused indexer among several isn't mentioned. Read-only: it never starts a search. A download that **needs a look** says why in the app's own words; an admin also gets a link to that app's queue page, where it can be imported or removed.

**Sign-in for the download apps** (T-046, `src/core/sign-in.ts`, in `/admin`): whether Sonarr, Radarr, Prowlarr and qBittorrent ask for a login at home. Each app holds its own setting and login; the hub reads and changes them through the apps' APIs and keeps nothing. Extra env from `core/compose.yml`: `PROWLARR_API_KEY`, `QBIT_URL`, `QBIT_PASSWORD`. Jellyfin admins only, changes from the hub's own pages only:

| Path | What |
|---|---|
| `GET /api/admin/sign-in` | each app: `on` (null with a `problem` when it can't say) and `user` |
| `PUT /api/admin/sign-in` | one app: `{"app", "on": true, "username", "password"}` or `{"app", "on": false}`; qBittorrent takes no login |
| `POST /api/admin/sign-in/qbittorrent` | corner's qBittorrent login, to show it |

**Anime audio** (T-039, `src/core/audio.ts`): with the `anime` module on, the request form of a show TMDB calls anime asks for the audio, the site's usual one ticked. It is a Sonarr quality profile, so it holds for the whole show; once Sonarr has the show, its page says which one it is on. Seerr drops a profile from anyone but its admins, so for them the hub makes the request as that person, then adds the profile with its own key while the request waits. If that fails, the request stands with the usual audio and the page says so.

Statuses on search cards and the details page: **Available**, **Partly available**, **Downloading n%** (the queue's average for that title, without stuck ones), **Requested**, **Waiting for approval**; from Seerr's media status. A card that isn't there and has no status gets **Request** (a movie: one click; a show: **Request…** opens its page, where its seasons are ticked checkboxes). Search card statuses read every page of Seerr's media list. Sonarr has no TMDB id for some shows (its API says `0`), and details pages and requests go by that id, so the hub asks Seerr for it by the show's TheTVDB id (T-058, `src/core/media.ts`; answers are kept for a day, "none" for an hour, a failure for half a minute). It does the same for the queue, history, Still looking and anime audio. A show Seerr doesn't know either says on its card that it can't be requested. If Seerr can't be asked, search still works without statuses or buttons, and the details page says what to run. The **Downloads** dock item (`modules/downloads/hub/index.tsx`) draws `media.downloads()`, `media.stuck()` (T-059: stuck, or finished but not taken in; the usual reasons in plain words, others as the app says them), `media.looking()` and `media.arrivals()`; one look at the queues per page. On Home it adds `media.downloadsNow()` and `media.yourRequests()` (T-035).

## Run it

From the repo root (an npm workspace, so module code outside `hub/` resolves its dependencies):

```bash
npm install
cli/bin/corner render --site sites/examples/two-modules/site.toml --out /tmp/corner-example
PORT=18196 python3 -I scripts/fake-jellyfin.py &    # sign in as ci / ci-pass (admin) or viewer / viewer-pass
# For series/movies panels against the same fake, also set: JELLYFIN_API_KEY=fake-jf-key
# SONARR_API_KEY=fake-sonarr-key RADARR_API_KEY=fake-radarr-key SONARR_URL=http://127.0.0.1:18196 RADARR_URL=http://127.0.0.1:18196
# and for requests and downloads (T-025): SEERR_API_KEY=fake-seerr-key SEERR_URL=http://127.0.0.1:18196
HUB_CONFIG=/tmp/corner-example/hub/hub.json HUB_STATE=/tmp/corner-example/state \
  JELLYFIN_URL=http://127.0.0.1:18196 npm -w hub run dev    # http://localhost:3080
```

Sign-in (T-022): Jellyfin accounts, from `JELLYFIN_URL` (default `http://jellyfin:8096`, the compose service). The hub keeps its database and session key in `HUB_STATE` (default `/state`); it stops at start if that folder can't be written. `/api/health` and `/api/theme.css` work without signing in; everything else of the hub's own needs a session.

| What | Command (repo root) |
|---|---|
| Build (standalone server in `hub/.next/standalone/hub/server.js`) | `npm -w hub run build` |
| Typecheck (after a build) | `npm -w hub run typecheck` |
| Unit tests (Vitest) | `npm -w hub test` |
| Smoke test against the built server (sign-in, admin, themes, series and movies against the fake) | `bash scripts/ci-hub-smoke.sh` |

## Giving a module a hub part (built-in mode)

1. In the module folder, write `hub/index.tsx` exporting a `HubModule` (types from `@corner/hub`, see `src/core/module.ts`): `panels` (React server components that receive the module's settings, the site name and the hub's `media` views; `wide: true` for one that should take the deck's whole width), optional `home` sections (the same shape, shown on Home after the core's own; a section that answers `null` is left out), an optional dock `icon` (a 24×24 `<svg>` drawn with `stroke="currentColor"`; without one the dock shows the name's first letter) and `api` routes (`method`, `path` like `items/:id`, `handler(request, {settings, path, params})`).
2. In `module.toml`: `[hub] entry = "hub/index.tsx"`.
3. Run `cli/bin/corner hub-registry` and commit `hub/src/generated/registry.ts` (CI fails if it's stale).

Example: `sites/examples/modules/example-web/hub/index.tsx`. Import only *types* from `@corner/hub`.

Every built-in module is compiled into the one hub image (D-002), the examples included; `hub.json` decides which are shown.

## Plugins (service mode, D-019)

A module installed at runtime (`corner module install`) runs in its own container; `hub.json` gives its `url` and `panels` (`mode = "service"`). The hub doesn't load its code: it proxies to it (`src/core/proxy.ts`) and frames its panels (`src/app/frame.tsx`).

- `/m/<id>/<path>` → the plugin's `/<path>`; `/api/m/<id>/<path>` → its `/api/<path>`.
- Credentials never go to a plugin; only content and caching headers come back (an allow list); bodies are buffered (10 MB) and sent with a length; every proxied response is CSP-sandboxed, so a plugin page is an opaque origin even on the hub's address. Details for plugin authors: `docs/modules/writing-a-plugin.md`.
- `GET /api/theme.css`: the install's theme (D-023; picked in `/admin`, else `corner`) as CSS variables, for the hub and plugin panels. Themes are JSON (`src/core/themes/*.json`), checked by `parseTheme` in `src/core/theme.ts`; the built-in default is `corner`. The layout (`src/app/globals.css`) uses only these variables.
- A plugin that's down gives 502 on its own paths only; the home page and `/api/health` don't call plugins. Health lists them under `services`.
- `bash scripts/ci-plugin-proxy.sh` runs the example plugin (Docker, or local `python3` without Docker) behind the built hub and checks all of this.

The hub can reach a plugin by its service name once the hub itself runs in the same compose project (Phase 1); until then, test against a published port as the script does.

Not here yet: admin, session gating for plugins (T-031), Clarence's old device paths (`api_aliases`), installing plugins from the hub (Store).
