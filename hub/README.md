# Hub

The web app of a corner-server install (T-005). Next.js 16 + React 19 + TypeScript, the same stack as Clarence's hub (D-001, D-010).

It reads `hub.json` (written by `corner render`, see `cli/README.md`) from `HUB_CONFIG` (default `/data/hub.json`) and shows each enabled module that has a hub part in the dock (in `site.toml` order, from `site.dock`); the deck shows the chosen module's panels (`/?m=<id>`, else the first). Top bar: site name (links home), clock, each person's light/dark/auto switch (cookie `corner_mode`), an Admin link for Jellyfin admins, who's signed in. `/admin` (admins only; others get a 404, visitors the sign-in page) shows the core version, the hub image version (`CORNER_IMAGE_VERSION`, baked in at build; `dev` outside an image), the site name and host (`site.hostname` in `hub.json`), and every module with its state: built in, plugin, on (no hub part), missing from this hub, or off (compiled in, not turned on). The states come from `adminView` in `src/core/admin.ts`. Its Themes section (T-023 step 3) picks the install's theme, copies any theme into an editor with a live preview, imports theme files and exports any theme. Custom themes and the active theme's id live in the hub database (`themes` and `settings`, migration core/2); `src/core/theme-store.ts` checks every stored theme again with `parseTheme` when it reads it. Admin API (Jellyfin admins; changes only as JSON from the hub's own pages): `GET`/`POST /api/admin/themes`, `GET` (export file)/`PUT`/`DELETE /api/admin/themes/<id>`, `PUT /api/admin/theme` `{"id": …}` to pick one. Built-in themes can't be changed or deleted; deleting the active theme goes back to `corner`. Built in: `corner` (default) and `Clarence` (T-023 step 4). A theme may name a built-in **backdrop** (`"backdrop": "canyon"`) and a glass `blur`. Backdrops (`src/core/backdrops.ts`) are pictures in `public/backdrops/<id>/<mood>.webp`, one per mood (part of the day), each with light or dark colours. The layout sets `<html data-backdrop data-mood>` (server clock first, then `mood-clock.tsx` every minute and on a mode switch); `theme.css` has a block per mood. Light and Dark pick the backdrop's own mood (canyon: morning, night). No uploads (D-023). `npm -w hub run build` copies `public/` and `.next/static` into the standalone output (`scripts/copy-standalone-assets.mjs`), so a local run serves what the image serves. Module APIs answer under `/api/m/<module>/<path>`; a module that is off, or a path it doesn't declare, gets a JSON 404 (405 for a wrong method). `GET /api/health` returns the core version and active modules (503 without a usable `hub.json`). `hub.json` is re-read when it changes; no restart needed.

## Run it

From the repo root (an npm workspace, so module code outside `hub/` resolves its dependencies):

```bash
npm install
cli/bin/corner render --site sites/examples/two-modules/site.toml --out /tmp/corner-example
PORT=18196 python3 -I scripts/fake-jellyfin.py &    # sign in as ci / ci-pass (admin) or viewer / viewer-pass
HUB_CONFIG=/tmp/corner-example/hub/hub.json HUB_STATE=/tmp/corner-example/state \
  JELLYFIN_URL=http://127.0.0.1:18196 npm -w hub run dev    # http://localhost:3080
```

Sign-in (T-022): Jellyfin accounts, from `JELLYFIN_URL` (default `http://jellyfin:8096`, the compose service). The hub keeps its database and session key in `HUB_STATE` (default `/state`); it stops at start if that folder can't be written. `/api/health` and `/api/theme.css` work without signing in; everything else of the hub's own needs a session.

| What | Command (repo root) |
|---|---|
| Build (standalone server in `hub/.next/standalone/hub/server.js`) | `npm -w hub run build` |
| Typecheck (after a build) | `npm -w hub run typecheck` |
| Unit tests (Vitest) | `npm -w hub test` |
| Smoke test against the built server | `bash scripts/ci-hub-smoke.sh` |

## Giving a module a hub part (built-in mode)

1. In the module folder, write `hub/index.tsx` exporting a `HubModule` (types from `@corner/hub`, see `src/core/module.ts`): `panels` (React server components that receive the module's settings and the site name) and `api` routes (`method`, `path` like `items/:id`, `handler(request, {settings, path, params})`).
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
