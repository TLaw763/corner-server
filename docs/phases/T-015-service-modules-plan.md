# Slice plan: T-015 Installable service modules (plugins)

> **Status:** Approved 2026-12-17 (owner: "You have my approval, you can proceed."). Builds what D-019 decided: plugins run in their own container, the hub only proxies to them and shows their panels in a frame.

- **Tracker item / phase:** T-015 · Phase 0/1 (not a Phase 0 gate item; it can land before or after the gate)
- **Decisions it depends on:** D-019 (plugins = service modules), ADR-0003 §1 `[hub] mode` (Accepted), D-001 (Python stdlib CLI), D-015 (catalog private). D-005 testing is still Proposed; this plan follows it (Vitest + Python `unittest`).
- **Branches (two PRs):**
  - **A** `feat/T-015a-module-install`: contract, validator, `corner module install/remove`, render. About 1 day.
  - **B** `feat/T-015b-hub-proxy`: hub proxy, framed panels, theme tokens, sample plugin, CI smoke test. About 1 to 1.5 days.
- **Order:** after PR #5 (T-006) merges, because B touches the hub and CI files it also changes.

## Behaviour
- **Before:** `module.toml` with `[hub] mode = "service"` is rejected ("not supported yet"). A module can only show in the hub if its TypeScript is compiled into the hub image. There is no way to add a module to an install without a new hub release.
- **After:**
  1. On the server: `corner module install ./weather-1.0.0.zip` (or a folder) checks the module and puts it in the install's own modules folder (`/srv/corner/modules/weather`). `--enable` also turns it on in `site.toml`. `corner render` and `docker compose up -d` then start its container. No hub rebuild, no new release.
  2. The hub shows the plugin's panels on the home page, each in a frame served through the hub (`/m/weather/panel`), styled with the hub's colours (`/api/theme.css`).
  3. The plugin's API answers at `/api/m/weather/…`, the same place a built-in module's API is. Devices and other modules don't need to know which kind it is.
  4. If the plugin's container is down, its panel says "Weather isn't responding" and the rest of the hub works. A plugin can't read the hub's page, cookies or other modules' data.
  5. `corner module remove weather` takes it out again (refused while it is still turned on; its data volume is kept until you delete it).

## The contract (what a plugin author writes)

```toml
# module.toml
id = "weather"
name = "Weather"
version = "1.0.0"
core = ">=0.1 <1.0"
summary = "Today's weather on the hub home page."

[compose]
file = "compose.yml"            # image only, no build (rules below)

[[settings]]
key = "city"
type = "string"
label = "Your town"
default = "Durban"

[hub]
mode = "service"
url = "http://weather-web:8080" # a service in compose.yml, inside the compose network
panels = [{ id = "today", title = "Weather", path = "/panel" }]
```

- **Requests the plugin gets:** `/m/<id>/<rest>` and `/api/m/<id>/<rest>` are both forwarded to `url` + `/<rest>` (the API under the plugin's own `/api/…`). Header `X-Forwarded-Prefix: /m/<id>` tells it where it is mounted; its pages should use relative links.
- **Settings reach the plugin as container environment**, the way they already do for every module: `corner.env` has `CORNER_WEATHER__CITY`, and its `compose.yml` maps it (`CITY: ${CORNER_WEATHER__CITY}`). Secrets go through the module's `.env` as today, never through the hub.
- **Theme:** `<link rel="stylesheet" href="/api/theme.css">` gives CSS variables (`--corner-bg`, `--corner-fg`, `--corner-accent`, `--corner-radius`, `--corner-font`). The hub has no theme yet, so these are its current plain colours; the theme work fills them in later without plugins changing.
- **Frame height:** the plugin posts `{ type: "corner:resize", height }` to its parent; the hub resizes the frame (capped).

## Changes

### PR A: contract, install, render
| Area | Files or components | What changes |
|---|---|---|
| contract | `cli/corner/modules.py` | Accept `mode = "service"` with `url` and `panels` (each `id`, `title`, `path` starting with `/`; ids unique). For service modules, `entry`, `api_aliases` and `[db]` are errors (ADR-0003 §1). `url` must be `http://<name>:<port>`; the port may be `{setting.key}` like `[compose] ports`. |
| compose rules | new `cli/corner/compose_rules.py` | Pure function over Compose's own JSON view (`docker compose -f compose.yml config --format json --no-interpolate`), so the CLI stays stdlib-only (no YAML parser). Rules for service modules: every service has `image` and no `build`; no `privileged`, `cap_add`, `devices`, `network_mode`, `pid`, `ipc`, host user namespace, `container_name` or extra networks; no Docker socket; bind mounts only from inside the module folder and read-only (data goes in named volumes); published ports only the ones `[compose] ports` declares (so the existing clash check covers them); `url`'s host must be one of its services. |
| install | new `cli/corner/install.py`, `corner module install <folder\|zip> [--site] [--upgrade] [--enable]` | Unpacks a zip into a staging folder (refuses symlinks, absolute or `..` paths, more than 2,000 files or 50 MB unpacked), loads and checks `module.toml`, runs the compose rules, and checks: only service modules (a built-in one needs a hub release, says so); the id isn't a repo module; `core` matches this version; `requires` are available. Then moves it into `<data_dir>/modules/<id>` in one rename. `--upgrade` keeps the old copy in `<data_dir>/modules/.previous/<id>` for one-step rollback. `--enable` appends an empty `[modules.<id>]` table to `site.toml` (defaults apply) after a backup copy, only if it isn't there. Prints the next commands. |
| remove | `corner module remove <id> [--site]` | Refuses if `site.toml` still turns it on, or if it is a repo module. Moves the folder to `.previous/` (not deleted). Says which named volumes still hold its data. |
| search paths | `cli/corner/cli.py`, `site.py` | `<data_dir>/modules` is always searched after the repo's folders. A repo update that adds a module with the same id is already a clear error ("also found at …"). |
| render | `cli/corner/render.py` | `hub.json` gets `hub: { mode, url, panels }` for service modules, with `{setting}` filled in; built-in modules get `mode: "builtin"`. hub.json `schema` stays 1 (the field is added, nothing removed), so an older hub just doesn't show plugins. |
| CI | `.github/workflows/ci.yml`, `scripts/ci-render-examples.sh` | Install the example plugin into a temp site with Docker's real `compose config`, render, and check hub.json; a set of bad plugins (privileged, socket mount, build, writable bind mount, undeclared port) must each be refused with its reason. |
| tests | `cli/tests/` | Contract validation, compose rules (on JSON fixtures, no Docker), zip safety (zip-slip, symlinks, size), install/upgrade/remove/enable on temp folders, render output. |
| docs | `cli/README.md`, `docs/architecture.md`, new `docs/modules/writing-a-plugin.md` | The commands; the plugin author's contract and rules above. |

### PR B: hub proxy, frame, sample plugin
| Area | Files or components | What changes |
|---|---|---|
| config | `hub/src/core/config.ts` | `HubJsonModule.hub` gets `mode`, `url`, `panels`. A service module is active when hub.json turns it on; it needs no registry entry. `missingModules` unchanged for built-in ones. |
| proxy | new `hub/src/core/proxy.ts`, routes `hub/src/app/m/[module]/[...path]/route.ts` and the existing `api/m/[module]/[...path]` | Forwards method, path, query and body (streamed) to the plugin. **Drops** the hub's `Cookie` and `Authorization` and hop-by-hop headers going in, and `Set-Cookie` coming back. Adds `Content-Security-Policy: sandbox allow-scripts allow-forms allow-popups` and `X-Content-Type-Options: nosniff` to every proxied response, so plugin pages run as an isolated origin even if opened outside the frame. No redirects followed; a `Location` pointing at the internal address is rewritten to the `/m/<id>/` prefix. 15 s timeout; request bodies over 10 MB refused. Plugin down or timing out → 502/504 JSON with a plain message. |
| panels | `hub/src/app/page.tsx`, new `hub/src/app/frame.tsx` (small client component) | A service panel is an `<iframe sandbox="allow-scripts allow-forms allow-popups" src="/m/<id><path>">` with a "isn't responding" fallback. Listens for `corner:resize` only from its own frame's window; height capped at 2,000 px. |
| theme | new `hub/src/app/api/theme.css/route.ts` | The token CSS variables, from the hub's current colours. |
| health | `hub/src/app/api/health/route.ts` | Lists service modules with `mode`; doesn't call them (health stays fast). |
| sample plugin | `sites/examples/modules/example-plugin/` (`module.toml`, `compose.yml`, `app/server.py`, `README.md`) | The official Python image from `public.ecr.aws/docker/library/python:3.13-alpine` (no Docker Hub, gotchas) with a ~60-line stdlib web server mounted read-only: a panel that shows its `greeting` setting and uses the theme, `GET /api/ping`, and a resize message. Doubles as the starting point for real plugins. |
| CI | `.github/workflows/ci.yml` hub job | Starts the example plugin with `docker run`, points the rendered hub.json `url` at it, starts the standalone hub, and checks with `curl`: panel frame on `/`; `/m/example-plugin/panel` proxied with the CSP sandbox header and no `Set-Cookie`; a `Cookie` sent to the hub doesn't reach the plugin (it echoes headers on a test path); `/api/m/example-plugin/ping` → 200; plugin stopped → 502 and the home page still loads. |
| tests | `hub/src/**/*.test.ts` | Header filtering both ways, Location rewrite, timeouts, body limit, config with mixed modes, resize message filtering. |
| docs | `hub/README.md`, `docs/modules/writing-a-plugin.md` | How the frame, prefix, theme and resize work. |

### PR A as built (2026-12-17)
Tighter than the table above, found while building; all within D-019:
- **Two Compose views:** `config --no-interpolate --no-normalize` (as written: YAML parsed, `include`/`extends` merged, `${…}` and `env_file` kept) for variables, `env_file` and value-less `environment` entries; then the normal view for everything else. Line regexes on the raw file were bypassable by YAML flow style, quoting and escapes (code review, 2026-12-17).
- **No `env_file`**: Compose inlines it, so the normal view can't show where values came from, and it could read the server's `.env`.
- **Shared project:** service and volume names may not clash with other modules' (or the core's `hub`); no `aliases` or fixed addresses on the default network.
- **Render re-checks** installed plugins with the site's real values (needs Docker once a plugin is on); `remove` is refused while an enabled module requires it; `--enable` on an `enabled = false` table is refused with what to change.
- **Bind mounts:** read-only from the module folder, or exactly `<data_dir>/<id>` writable (the install's data layout, D-003), never a folder inside it (the container could swap it for a link to anywhere on the host).
- **Variables:** a plugin's compose file may only use its own `CORNER_<ID>__…` settings and `CORNER_DATA`, `CORNER_SITE_NAME`, `CORNER_CORE_VERSION`: render's includes read the whole `.env`, so without this a plugin could interpolate another module's secret.
- **Refused too:** `deploy` (can hand out GPUs), top-level `secrets`/`configs`, `[[setup]]` steps and `[host]` units (they run on the server itself), a `.env` file in the plugin, ids the server uses (`modules`, `backups`, `hub`, `core`, `corner`, `bridge`).
- Service keys are an allowlist (`SERVICE_KEYS`), not a denylist.
- Fixtures of Compose's JSON recorded on brook (Compose v5.8.1) in `cli/tests/fixtures/`.

### PR B as built (2026-12-17)
- **API path:** `/api/m/<id>/<path>` goes to the plugin's `/api/<path>` (pages: `/m/<id>/<path>` → `/<path>`), so a framed page reaches its API with a relative `api/…`. The plugin guide said `/<path>` for both before; corrected. The plugin's root on the hub is `/m/<id>` for both, and that is what `X-Forwarded-Prefix` says.
- **CORS** for `Origin: null` only when the `Referer` is one of that plugin's pages on this hub (any sandboxed frame on any site sends `Origin: null`). Preflights from its own frames are answered by the hub.
- **Also dropped going in:** `Expect` (Node's fetch refuses it, so curl uploads over 1 MB failed).
- **Bodies are buffered** (10 MB at most) and sent with a `Content-Length`: Python's `http.server` and `wsgiref` can't read chunked bodies (code review). The timeout starts once the body is in and covers waiting for the plugin's answer to start: neither a slow upload nor a long download counts.
- **Response headers are an allow list** (`ALLOW_RESPONSE`), not a deny list (code review: HSTS, `Alt-Svc`, `Link` would apply to the hub's whole origin).
- Redirects already under `/m/<id>/` or `/api/m/<id>/` are not prefixed again. Built-in module APIs answer `HEAD` (as GET, no body) and `OPTIONS` (204) as Next did before the route exported them.
- **Fallback:** the proxy answers a page request with a small sandboxed HTML page ("isn't responding") shown in the frame, so the frame needs no script to detect a dead plugin.
- `skipTrailingSlashRedirect` in `next.config.ts` (Next redirected `/m/<id>/` to `/m/<id>`, breaking relative links); `/m/<id>` redirects 308 to `/m/<id>/`.
- `hub.json` panel paths and URLs are checked again in the hub (one leading `/`, no `.`/`..` segments, http(s) only, no credentials, `panels` a list); unusable plugins appear in `missing` with the reason, and a broken entry can't take the hub down.

## Checks
- **Data or schema changes:** none in the hub DB. hub.json gains fields, keeps `schema = 1`. Installed plugins live in `<data_dir>/modules/`; their data in their own named volumes, so backups (later) must include both.
- **Security:**
  - Plugins run in their own container with no extra privileges, no host network, no Docker socket and no writable bind mounts: the compose rules refuse anything else at install time.
  - Plugin pages and API responses are sandboxed by CSP and the iframe: a plugin's script can't read the hub's page, cookies or storage, even though it is served from the hub's address. The hub's cookies and auth headers are never forwarded to a plugin (matters once the hub has a login).
  - Install only from a folder or zip the owner chose. D-019 says installs come only from the private catalog; there is no catalog download yet, so for now "from the catalog" means the owner copied it from there. The Store download comes with the catalog repo.
  - The checks run when installing. Someone editing an installed plugin folder by hand afterwards isn't re-checked by `render` (same trust as editing `site.toml`); `corner module check <id>` re-runs them if wanted.
- **Platforms:** the compose rules need Docker on the server (brook has Compose v5.8.1). The Fedora laptop has no Compose provider, so the Docker-based check runs in CI; the rule logic is unit-tested on JSON fixtures everywhere.
- **Effect on existing users:** none. brook doesn't run the hub yet; Clarence isn't touched (R-004, R-005). Built-in modules behave exactly as before.

## Risks
- **The proxy only works when the hub can reach the plugin's container by name.** That's true once the hub itself runs in the same compose project (Phase 1, hub service in compose). Until then CI tests the proxy against a published port. I'll make sure nothing in the design assumes the hub runs outside compose.
- **Next.js route handlers and streaming bodies:** forwarding a request body with `fetch` needs `duplex: "half"` in Node 22; I'll check the installed Next 16.5 and Node versions before relying on it, and test uploads in CI.
- **Sandboxed frames get an opaque origin:** a plugin page that calls its own API with `fetch` makes a cross-origin request (`Origin: null`). The proxy will answer CORS for `null` on that plugin's own paths only, without credentials. If a plugin truly needs more (e.g. same-origin storage), it would have to be a built-in module.
- **`docker compose config --format json --no-interpolate` output shape** may differ between Compose versions (CI 5.1.x, brook 5.8.x). Tests pin fixtures from both; the CI job runs the real command.
- **Plugins look less native than built-in panels** (accepted in D-019).

## Verification plan
- **Unit:** Python `unittest` for contract, rules, zip safety, install/remove/render; Vitest for proxy and config. Locally and in CI.
- **Integration (CI):** real `docker compose config` for good and bad plugins; standalone hub + running example plugin with the `curl` checks listed in PR B.
- **Manual (owner), after Phase 1 puts the hub on brook:** `corner module install` the example plugin on brook, open `http://brook.local`, see its panel; stop its container and see the "isn't responding" notice. I'll write it as a checklist in the PR. Not possible before the hub runs on brook.

## Rollback
Revert either PR. Nothing deployed depends on them yet. On an install: `corner module remove <id>` moves a plugin out; `--upgrade` keeps the previous copy in `.previous/`.

## Out of scope
- The hub **Store** page and installing from the hub UI (needs the host bridge and the `corner-packs` catalog repo, ADR-0003 §4-5).
- Downloading from the catalog, signatures or checksums (catalog repo comes first).
- Plugins with hub DB tables or `api_aliases` (built-in only, by design).
- A setup-wizard page for plugin settings (comes with the wizard; until then defaults, or edit `site.toml`).
- Running the hub in compose on brook (Phase 1 / T-017).
