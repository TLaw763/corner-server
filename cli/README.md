# `corner` CLI

Reads an install's `site.toml`, checks it against the modules' `module.toml` files (ADR-0003) and renders what Docker and the hub need. Python 3.11+ standard library only (D-001): nothing to install.

## Commands (T-004)

| Command | What it does |
|---|---|
| `corner check [--site FILE]` | Checks `site.toml`, every module it turns on, settings, secrets, dependencies and ports. Writes nothing. Lists modules with a root step (D-018). |
| `corner render [--site FILE] [--out DIR]` | Same checks, then writes `compose.generated.yml`, `corner.env` and `hub.json` (default: next to `site.toml`). Writes nothing if any check fails, and replaces the three files together. The data folder must exist; an empty owner-only `.env` is created there if missing. |
| `corner hub-registry [--check]` | Developers: writes `hub/src/generated/registry.ts` from modules' `[hub] entry` (T-005); `--check` fails if it is stale. |
| `corner modules [--site FILE]` | Lists the modules this checkout has (and, with `--site`, the installed plugins), and fails listing any broken `module.toml`. |
| `corner module install SOURCE [--site FILE] [--upgrade] [--enable]` | Checks a plugin folder or zip (contract, then Docker Compose's view of its `compose.yml` against the plugin rules) and installs it into `<data_dir>/modules/<id>`. `--enable` adds `[modules.<id>]` to `site.toml` (old copy kept as `site.toml.bak`). Needs Docker. T-015, [writing a plugin](../docs/modules/writing-a-plugin.md). |
| `corner module remove ID [--site FILE]` | Moves an installed plugin to `<data_dir>/modules/.previous/`; refused while `site.toml` still names it. |
| `corner module check ID [--site FILE]` | Re-runs the install checks on an installed plugin. |

Once a plugin is installed and turned on, `check` and `render` re-run its plugin checks with the site's real values (a setting can end up in a mount or port), so they need Docker on that machine.

`--site` defaults to `/srv/corner/site.toml`. Exit code 1 and one plain line per problem when something is wrong.

Run from a checkout: `cli/bin/corner …`. On an install: `ln -s ~/corner-server/cli/bin/corner ~/.local/bin/corner`.

Starting the stack (until `corner apply` exists):

```bash
docker compose --env-file /srv/corner/corner.env -f /srv/corner/compose.generated.yml up -d
```

`--env-file corner.env` is needed so Compose sees `COMPOSE_PROFILES`.

## What render produces

- **`compose.generated.yml`**: the compose project name and one `include` per enabled module's `compose.yml` (Compose ≥ 2.20). Module files are used as they are; nothing parses YAML. Each include reads `corner.env` and the install's `.env`, so a secret added after rendering is still picked up.
- **`corner.env`**: `COMPOSE_PROFILES` (enabled module ids), `CORNER_SITE_NAME`, `CORNER_DATA`, `CORNER_CORE_VERSION`, and every non-secret setting as `CORNER_<MODULE>__<KEY>` (e.g. `tv-samsung` + `tv.host` → `CORNER_TV_SAMSUNG__TV_HOST`). Lists and tables are JSON. Module compose files refer to these as `${…}`.
- **`hub.json`**: core version, site name, and per enabled module (in dependency order) its id, name, version, kind, `provides`, non-secret settings with defaults filled in, and hub part: `{mode: "builtin", entry, api_aliases}` or `{mode: "service", url, panels}` (url port filled in).

## site.toml

```toml
[site]
name = "brook"
data_dir = "/srv/corner"         # optional; default: the folder site.toml is in
compose_project = "corner"       # optional; Clarence keeps "entertainment"

[modules.tv-samsung]             # a table turns the module on
tv.host = "192.168.1.20"
tv.inputs = { box = 1, wii = 2 } # a `map` setting

[modules.games-ps3]
enabled = false                  # keeps the answers, module off
```

Rules the checks enforce:
- Unknown keys, modules or settings are errors (typos never pass silently).
- **Secrets** (`type = "secret"` or `scope = "secret"`) go only in the install's `.env` under their `CORNER_…` name; one in `site.toml` is an error, and they never reach `corner.env` or `hub.json`.
- Settings get their module default when not answered; a `when` setting only counts when its condition holds.
- `requires` must be met by an enabled module's id or `provides`; `conflicts` and dependency loops stop the render; modules must accept this core's version (`VERSION`).
- Declared `[compose] ports` (numbers, or `"{setting.key}"` naming a `port`/`int` setting) must not clash.
- `when` conditions are worked out until stable, so the order settings are declared in doesn't matter. Two keys that make the same `CORNER_…` name (`tv.host`, `tv_host`) are refused.
- A broken `module.toml` only stops sites that name that module; `check` warns about the others.

Modules are found in `modules/` and `hardware/` of this checkout, plus `[site] module_paths` (relative to `site.toml`; used by `sites/examples/`), plus installed plugins in `<data_dir>/modules/`. A plugin with the same id as a module of the checkout is an error.

## Tests

```bash
python3 -m unittest discover -s cli/tests -t cli      # layer 2, from the repo root
bash scripts/ci-render-examples.sh                    # layer 1, needs Docker Compose >= 2.20
bash scripts/ci-plugin-install.sh                     # plugin install + refusals, needs Docker Compose >= 2.20
```

Not built yet (later tracker items): `setup`, `scan`, `apply`, `bridge`, `update`, `rollback`, `adopt`, `pack`.
