# Slice plan: T-005 Hub shell skeleton

> **Status:** Approved 2026-12-16 with D-019 in mind (owner: "We can go with your recomendation"). This slice builds the built-in mode only; the registry and config treat `[hub] mode` so T-015 can add service modules without reworking the shell.

- **Tracker item / phase:** T-005 · Phase 0 (second half of the exit gate: "a hub that shows only those modules")
- **Decisions it depends on:** D-001 (stack), D-002 (one prebuilt image), D-010 (Clarence's code shape), ADR-0003 §1 `[hub]` (all Accepted). D-005 testing is still Proposed; this plan follows it (Vitest).
- **Branch:** `feat/T-005-hub-shell`
- **Estimate:** about 1 to 1.5 days.

## Behaviour
- **Before:** `corner render` writes `hub.json`, but nothing reads it. There is no hub.
- **After:** `hub/` is a Next.js app that reads `hub.json` at startup and shows a home page with a panel for each **enabled** module that has a hub part. Module APIs answer under `/api/m/<module>/…`. A turned-off module's panel is not shown and its API returns 404. `GET /api/health` reports the core version and enabled modules. Builds to a standalone server, ready for T-006 to put into an image.

## Changes
| Area | Files or components | What changes |
|---|---|---|
| hub app | `hub/` (`package.json`, `next.config.ts`, `tsconfig.json`, `src/app/…`) | Next.js 16.5.1 + React 19.3.1 + TypeScript, npm with `package-lock.json`, `output: "standalone"`: the same versions and shape as Clarence's hub, so features port over (D-010). Plain page and minimal CSS; no theme yet. |
| module API for hub parts | `hub/src/core/module.ts` | `defineHubModule({ id, panels, api })`: a panel is a React server component that receives the module's settings; `api` maps a method and sub-path to a handler. Typed, so a module can't register under another module's id. |
| registry | `hub/src/generated/registry.ts` (committed), new `corner hub-registry [--check]` | `corner` (Python, reads `module.toml`) writes one import per module that declares `[hub] entry`. The file is committed so the Docker build needs no Python. CI runs `--check` and fails if it is stale. |
| config loading | `hub/src/core/config.ts` | Reads `hub.json` from `HUB_CONFIG` (default `/data/hub.json`), checks `schema == 1`, and keeps only modules that are both enabled and in the registry. A missing or broken `hub.json` shows a plain "run corner render" page, not a crash. |
| API routing | `hub/src/app/api/m/[module]/[...path]/route.ts`, `hub/src/app/api/health/route.ts` | One catch-all route sends each request to the module's handler. Unknown, turned-off or unmatched requests return 404 as JSON. |
| sample module | `sites/examples/modules/example-web/hub/index.ts` + `module.toml` `[hub] entry` | A panel showing its `greeting` setting, and `GET /api/m/example-web/ping` returning `{ok:true}`. |
| build wiring | `next.config.ts` | Module hub code lives outside `hub/` (in `modules/<id>/hub/`, as ADR-0003 says), so set the Turbopack and tracing root to the repo root. **Technical risk:** see Risks. |
| CI | `.github/workflows/ci.yml` | New `hub` job: `npm ci`, `typecheck`, `vitest run`, `next build`, then a smoke test that starts the standalone server with the rendered example `hub.json` and checks the panels and APIs with `curl`. Adds `corner hub-registry --check` to the `corner` job. |
| tests | `hub/src/**/*.test.ts`, `cli/tests/` | Vitest: config filtering, API dispatch (404 rules), registry shape. Python: `hub-registry` output and `--check`. |
| docs | `hub/README.md`, `docs/architecture.md`, `context/environment.md` | How to run it locally, how to add a module's hub part, and the commands. |

## Checks
- **Data or schema changes:** none. The hub DB (`node:sqlite`) and module migrations are left out (see Out of scope).
- **Security:** no login yet. The hub isn't deployed anywhere in this slice, so nothing is exposed. The API returns 404 for turned-off modules, and `hub.json` holds no secrets (T-004 makes sure of that).
- **Platforms:** built and tested on Node 22 (laptop v22.23.4, CI 22.x), the same as Clarence's image (`node:22-slim`).
- **Effect on existing users:** none. brook and Clarence don't run it yet.

## Risks
- **Module code outside `hub/`:** Next.js 16 with Turbopack may refuse imports from outside the app folder, or the standalone output may nest under `hub/`. I'll try `turbopack.root` and `outputFileTracingRoot` first. If that fails, the fallback is to copy module hub code into `hub/src/modules/` at registry time. That changes no contract, but is messier. If neither works, I'll stop and ask before amending ADR-0003.
- **Slow internet:** `npm ci` downloads about 300 MB for Next. I'll add retry settings to `.npmrc` and avoid downloads in parallel.
- **Next 16 API changes since my training data:** I'll check the installed version's docs and types before using route handler and config options.

## Verification plan
- **Unit:** Vitest for the hub core and Python `unittest` for `hub-registry`, locally and in CI.
- **Integration:** in CI and locally (Node is on the laptop, so no Docker needed), run `next build` and start `node .next/standalone/…/server.js` with `HUB_CONFIG` pointing at the rendered `two-modules` and `minimal` examples. Then check:
  - `GET /` shows the example-web panel and its greeting;
  - `GET /api/m/example-web/ping` → 200;
  - `GET /api/m/example-worker/x` → 404;
  - `GET /api/health` lists the enabled modules;
  - with no `hub.json`, `GET /` shows the setup message.
- **Manual (owner):** optional. Open the dev server on the laptop and look at the page. No brook step until T-006 ships an image.

## Rollback
Revert the PR. Nothing deployed depends on it.

## Out of scope
- Login, theme, admin pages and the setup wizard UI (Phase 1 and later).
- Hub DB, `corner_migrations` and module migrations: a new tracker item (T-013) before the first module with tables.
- `api_aliases` (Clarence's old device paths, such as `/api/tv/launcher`): needs rewrites. A new tracker item (T-014) for Phase 2, when `tv-samsung` is ported.
- Docker image, GHCR and the hub service in compose: T-006.
- Porting any real Clarence feature.
