# Hub

The web app of a corner-server install (T-005). Next.js 16 + React 19 + TypeScript, the same stack as Clarence's hub (D-001, D-010).

It reads `hub.json` (written by `corner render`, see `cli/README.md`) from `HUB_CONFIG` (default `/data/hub.json`) and shows a panel for each enabled module that has a hub part. Module APIs answer under `/api/m/<module>/<path>`; a module that is off, or a path it doesn't declare, gets a JSON 404 (405 for a wrong method). `GET /api/health` returns the core version and active modules (503 without a usable `hub.json`). `hub.json` is re-read when it changes; no restart needed.

## Run it

From the repo root (an npm workspace, so module code outside `hub/` resolves its dependencies):

```bash
npm install
cli/bin/corner render --site sites/examples/two-modules/site.toml --out /tmp/corner-example
HUB_CONFIG=/tmp/corner-example/hub.json npm -w hub run dev        # http://localhost:3080
```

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

Every built-in module is compiled into the one hub image (D-002), the examples included; `hub.json` decides which are shown. Modules installed at runtime (service mode, D-019) come with T-015. Not here yet: login, theme, admin, hub database, Clarence's old device paths (`api_aliases`).
