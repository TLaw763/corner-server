# Writing a plugin (service module)

A **plugin** is a module that can be installed on a running server without a new hub release (D-019, ADR-0003 §1). It runs in its own container; the hub forwards requests to it and shows its panels in a frame. Plugin code never runs inside the hub, and never on the server itself.

The working example is [`sites/examples/modules/example-plugin`](../../sites/examples/modules/example-plugin/): copy it to start.

## The folder

```
weather/
  module.toml     what it is, its settings, its hub panels
  compose.yml     its containers (prebuilt images only)
  app/            anything the container needs, mounted read-only (optional)
  README.md
```

The folder name, the `id` in `module.toml` and the compose profile are the same word.

## module.toml

```toml
id = "weather"
name = "Weather"
version = "1.0.0"
core = ">=0.1 <1.0"                 # corner-server versions it works with
summary = "Today's weather on the hub home page."

[compose]
file = "compose.yml"
ports = []                          # host ports it publishes, if any (most plugins need none)

[[settings]]                        # questions for the owner; see ADR-0003 §2
key = "city"
type = "string"
label = "Your town"
default = "Durban"

[hub]
mode = "service"
url = "http://weather-web:8080"     # one of its services, inside the compose network; port may be "{setting.key}"
panels = [{ id = "today", title = "Weather", path = "/panel" }]
```

A plugin may list media folders it wants made (`[storage] media = ["podcasts"]`, under the install's media folder), but its container can't mount them: plugins only get their own folder. Useful only for the install's other apps (e.g. Jellyfin reads them).

Not allowed in a plugin (they need a hub release or would change the server): `[hub] entry`, `api_aliases`, `[db]`, `[[setup]]`, `[host]`, a `.env` file, and the ids `modules`, `backups`, `hub`, `core`, `corner`, `bridge`, `apps`, `homepage` (folders the install uses). Service names `hub`, `jellyfin`, `homepage` and `uptime-kuma` belong to the core services.

## compose.yml rules

`corner module install` asks Docker Compose for its view of the file (twice: as written, and as it would run) and refuses anything outside these rules. `corner render` and `corner check` run the same checks again with the site's real setting values, so they need Docker once a plugin is installed.

| Allowed | Refused |
|---|---|
| `image` (prebuilt), `profiles: ["<id>"]` on every service | `build` |
| its own settings `${CORNER_<ID>__<KEY>}`, `${CORNER_DATA}`, `${CORNER_SITE_NAME}`, `${CORNER_CORE_VERSION}`; `$$` for a literal `$` | any other variable (other modules' settings and secrets) |
| bind mounts from its own folder, read-only (`./app:/app:ro`) | writable mounts of its folder; any other host path; the Docker socket |
| its data folder `${CORNER_DATA}/<id>` as a whole (writable) | a folder *inside* it (the container could swap it for a link to anywhere) |
| its own named volumes | `external` volumes, custom volume names, volume drivers |
| the default network, as is | other networks, `network_mode`, host network; `aliases` or fixed addresses on it |
| service and volume names nobody else uses | a name another module (or the core's `hub`) already uses: all modules share one compose project |
| every `environment` entry with a value | `- NAME` with no value (Docker would copy it from the server's environment) |
| published ports listed in `[compose] ports` | any other published port |
| everyday keys: `environment`, `command`, `user`, `read_only`, `healthcheck`, `restart`, `expose`, `tmpfs`, `mem_limit`, `cpus`, … | `privileged`, `cap_add`, `devices`, `deploy`, `pid`, `ipc`, `security_opt`, `container_name`, `env_file`, `secrets`, `configs`, … |

`include` and `extends` work, but whatever they bring in is checked by the same rules.

The full list is `SERVICE_KEYS` in [`cli/corner/compose_rules.py`](../../cli/corner/compose_rules.py).

**Settings** reach the container as environment: map them in `compose.yml` (`CITY: ${CORNER_WEATHER__CITY}`). **Secrets** (`type = "secret"`) are set by the owner in the server's `.env` and reach the plugin the same way; they never go through the hub.

## What the plugin serves

The hub forwards, to `url`:

| Hub path | Plugin path | For |
|---|---|---|
| `/m/<id>/<path>` | `/<path>` | pages: each panel's `path` is framed from here |
| `/api/m/<id>/<path>` | `/api/<path>` | the API, for other modules and scripts |

So keep the API under `/api/` on the plugin: a page at `/panel` then reaches it with a relative `fetch("api/ping")` (through `/m/<id>/api/ping`). Use relative links in pages; `/m/<id>` redirects to `/m/<id>/` so they resolve. The plugin's root on the hub is `/m/<id>` (its `/api/x` is also `/m/<id>/api/x`), and every request says so in `X-Forwarded-Prefix: /m/<id>`, so frameworks that read it (Flask `ProxyFix(x_prefix=1)`, a FastAPI `root_path`) build correct links. A redirect to its own address (`http://<service>:<port>/x` or `/x`) is rewritten to `/m/<id>/x`; one already under `/m/<id>/` or `/api/m/<id>/` is left alone.

**Sandbox.** Every proxied response gets `Content-Security-Policy: sandbox allow-scripts allow-forms allow-popups` (added to the plugin's own CSP, if any) and the panel frame has the same flags, so plugin pages run as an *opaque origin*: they can't read the hub's page, cookies or storage, even though they share its address. What that means for a plugin:

- No cookies, `localStorage` or service workers in the page. Keep state on the plugin's server.
- A `fetch()` from the page to its own API is cross-origin (`Origin: null`). The hub allows it, without credentials, only when the `Referer` is one of this plugin's pages on this hub, so don't set `Referrer-Policy: no-referrer`.
- The hub drops, going in: `Cookie`, `Authorization`, `Proxy-Authorization`, `Forwarded`/`X-Forwarded-*` from the client, `Expect` and hop-by-hop headers. Coming back it passes only content and caching headers (`Content-Type`, `Content-Disposition`, `Content-Range`, `Cache-Control`, `ETag`, `Last-Modified`, `Location`, `Retry-After`, `Allow`, the plugin's own CSP, and a few more: `ALLOW_RESPONSE` in `hub/src/core/proxy.ts`). Anything else, such as `Set-Cookie`, `Strict-Transport-Security` or `Link`, is dropped.
- Request bodies arrive whole with a `Content-Length` (never chunked), so the simplest server works.

**Who is signed in (T-022).** When the browser's request carries the hub's session, the hub adds `X-Corner-User` (the Jellyfin user id), `X-Corner-User-Name` (URI-encoded: decode it, names can be any Unicode) and `X-Corner-Admin` (`1` or `0`). Copies of these headers sent by a browser are always removed by the hub. That isn't a guarantee for every request a plugin gets: any other container on the install's network (another plugin, a service module) can reach the plugin by its service name and send these headers itself. So treat them as a hint about the person using the hub, not as proof for anything that matters (admin actions, other people's data) until T-031 adds a check the plugin can verify. They are **often missing**: a sandboxed page can't send the hub's cookie, so requests made from inside a panel (its `fetch()` calls, images, scripts, links) usually arrive without them; the panel's first load from the hub page usually has them. Until T-031 gives frames a way to carry the user, treat a missing user as "someone on the home network", and don't build per-user features on these headers alone. The hub doesn't yet require a session for plugin pages and APIs (T-031); it does for its own pages and built-in modules.

**Limits.** Once the hub has the whole request, the plugin must start answering within 15 s (then 504); a slow upload doesn't count. Request bodies over 10 MB get 413. If the plugin is down, pages get a short "isn't responding" page (shown in the frame) and the API a 502 JSON `{ "error": "unreachable" }`; the hub's home page still loads.

- **Theme:** `<link rel="stylesheet" href="/api/theme.css">` gives the install's active theme (D-023) as CSS variables: `--corner-font`, `--corner-radius-lg`, `--corner-radius-md`, `--corner-radius-sm`, and the colours `--corner-bg`, `--corner-surface`, `--corner-surface-2`, `--corner-fg`, `--corner-muted`, `--corner-border`, `--corner-accent`, `--corner-accent-fg`, `--corner-ok`, `--corner-warn`, `--corner-danger`. They switch between light and dark with the viewer's choice (your frame follows the hub through `prefers-color-scheme`). Your panel sits on a hub panel (`--corner-surface`), so keep your page's background transparent. `--corner-radius` and `--corner-radius-small` still work (same as `-lg` and `-sm`). Some colours can be see-through (the Clarence theme's glass `--corner-surface`), so don't paint them over each other as solid. `--corner-blur` (glass blur, `0px` for most themes) and `--corner-backdrop` (the hub's picture, only with a backdrop theme) are there too; a panel normally needs neither. Use the variables, never fixed colours: the admin can change the theme.
- **Height:** `parent.postMessage({ type: "corner:resize", height }, "*")` sizes the frame (40 to 2,000 px). Only messages from the panel's own frame count.

## Installing

On the server, as the normal user (no sudo):

```bash
corner module install ./weather --enable       # or ./weather-1.0.0.zip
corner render
docker compose --env-file /srv/corner/corner.env -f /srv/corner/compose.generated.yml up -d
```

- Installed plugins live in `/srv/corner/modules/<id>`, outside the corner-server checkout, so updates don't touch them.
- `--upgrade` replaces an installed copy and keeps the old one in `/srv/corner/modules/.previous/<id>`.
- `corner module remove <id>` (after taking `[modules.<id>]` out of `site.toml`) moves it to `.previous/`; its data folder and volumes stay until you delete them.
- `corner module check <id>` re-runs the checks on an installed plugin.
- Zips may hold the module at the top or in one folder; links, `..` paths, more than 2,000 files or 50 MB are refused.
