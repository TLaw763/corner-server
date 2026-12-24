# `corner` CLI

Reads an install's `site.toml`, checks it against the modules' `module.toml` files (ADR-0003) and renders what Docker and the hub need. Python 3.11+ standard library only (D-001): nothing to install.

## Commands (T-004)

| Command | What it does |
|---|---|
| `corner check [--site FILE]` | Checks `site.toml`, every module it turns on, settings, secrets, dependencies and ports. Writes nothing. Lists modules with a root step (D-018). |
| `corner render [--site FILE] [--out DIR]` | Same checks, then writes `compose.generated.yml`, `corner.env`, `hub/hub.json` and Homepage's `homepage/*.yaml` (default: next to `site.toml`). Writes nothing if any check fails, and replaces the files together. The data folder must exist; an empty owner-only `.env` is created there if missing. |
| `corner up [--site FILE] [--pull] [--timeout S]` | Renders (next to `site.toml`), runs doctor's storage checks (refuses under `min_free_gb`), makes the enabled modules' media folders (`[storage] media`) and missing mount folders under the install's folders as this user (a missing folder elsewhere, like the media folder, is an error), refuses ports another program holds, runs `docker compose up -d --remove-orphans` and waits until every service is healthy; prints a status table and the addresses; then sets up Uptime Kuma (T-033) and runs every enabled module's `[[setup]]` steps (T-024, below). A failed step makes it exit 1 with the step's message; the services stay up. T-020, [install 03](../docs/install/03-core.md). |
| `corner doctor [--site FILE]` | Checks without changing anything: data and media folders exist and are writable, free space on each disk (warn under `[core] warn_free_gb`, 60; fail under `min_free_gb`, 10), modules' media folders made and on one filesystem (hardlinks), Docker reachable, ports free or held by this install. One `ok`/`warn`/`FAIL` line each with what to do; exit 1 on a FAIL. T-021. |
| `corner down [--site FILE]` | `docker compose down --remove-orphans`: containers go (also those of modules turned off since the last `up`), data stays. |
| `corner status [--site FILE]` | Each service's state, health and ports; exit 1 if any isn't running. |
| `corner logins [show\|set] [kuma\|jellyfin] [--check] [--site FILE]` | The app logins and keys corner keeps, from the install's `.env`: Uptime Kuma's login (T-033) and Jellyfin's API key (D-024). Passwords and keys stay hidden unless you ask with `show kuma` / `show jellyfin` (plain `show` means Kuma); a Jellyfin key not made yet is only noted in the plain list (exit 0), and is an error when you name `jellyfin`; `--check` tries each one and says `login works` / `key works`. `set kuma` asks for a login made in Kuma's own screen, checks it and saves it. `set jellyfin` asks once for a Jellyfin admin login, makes (or reuses) an API key named "corner", signs out and saves only the key (`CORNER_CORE__JELLYFIN_API_KEY`). Both need a terminal. |
| `corner backup [--list] [--site FILE]` | Saves `site.toml`, installed plugins and the folders modules name in `[backup]` into one owner-only `<data_dir>/backups/<kind>-<time>.tar.gz` while the services run. SQLite databases go through SQLite's online backup and `PRAGMA integrity_check`; a damaged one stops the backup. The archive is read back whole before it gets its name. Refuses if it would leave less than `min_free_gb`. Never holds media or `.env`. `--nightly` is what the timer runs: it also removes nightly backups past `backup_daily` / `backup_weekly`. T-042, [install 08](../docs/install/08-backups.md). |
| `corner restore NAME\|FILE [--yes]`, `corner restore --undo` | Unpacks and checks a backup, asks, stops the services, swaps the folders in and runs `corner up`. What it replaced goes to `backups/before-restore-<time>/`, which `--undo` puts back. If a move fails, the earlier ones are taken back. |
| `corner hub-registry [--check]` | Developers: writes `hub/src/generated/registry.ts` from modules' `[hub] entry` (T-005); `--check` fails if it is stale. |
| `corner modules [--site FILE]` | Lists the modules this checkout has (and, with `--site`, the installed plugins), and fails listing any broken `module.toml`. |
| `corner module install SOURCE [--site FILE] [--upgrade] [--enable]` | Checks a plugin folder or zip (contract, then Docker Compose's view of its `compose.yml` against the plugin rules) and installs it into `<data_dir>/modules/<id>`. `--enable` adds `[modules.<id>]` to `site.toml` (old copy kept as `site.toml.bak`). Needs Docker. T-015, [writing a plugin](../docs/modules/writing-a-plugin.md). |
| `corner module remove ID [--site FILE]` | Moves an installed plugin to `<data_dir>/modules/.previous/`; refused while `site.toml` still names it. |
| `corner module check ID [--site FILE]` | Re-runs the install checks on an installed plugin. |

Once a plugin is installed and turned on, `check` and `render` re-run its plugin checks with the site's real values (a setting can end up in a mount or port), so they need Docker on that machine.

`--site` defaults to `/srv/corner/site.toml`. Exit code 1 and one plain line per problem when something is wrong.

Run from a checkout: `cli/bin/corner …`. On an install: `ln -s ~/corner-server/cli/bin/corner ~/.local/bin/corner`.

`corner up/down/status` call Docker Compose as `docker compose --env-file <dir>/corner.env -f <dir>/compose.generated.yml …` (`--env-file corner.env` is needed so Compose sees `COMPOSE_PROFILES`); use the same for `logs` or `exec`.

## What render produces

- **The core** (`core/module.toml`, `core/compose.yml`: hub, Jellyfin, Homepage, Uptime Kuma) is always on and comes first; its settings go in `[core]`. Images are pinned and come from GHCR, not Docker Hub.
- **`compose.generated.yml`**: the compose project name and one `include` per enabled module's `compose.yml` (Compose ≥ 2.20). Module files are used as they are; nothing parses YAML. Each include reads `corner.env` and the install's `.env`, so a secret added after rendering is still picked up.
- **`corner.env`**: `COMPOSE_PROFILES` (enabled module ids), `CORNER_SITE_NAME`, `CORNER_DATA`, `CORNER_CORE_VERSION`, `CORNER_RENDERED` (where render wrote), and facts about the machine for the core's compose file (`CORNER_UID`/`CORNER_GID` of the user rendering, so app containers write as them; `CORNER_HOSTNAME`; `CORNER_TZ`), and every non-secret setting as `CORNER_<MODULE>__<KEY>` (e.g. `tv-samsung` + `tv.host` → `CORNER_TV_SAMSUNG__TV_HOST`). Lists and tables are JSON. Module compose files refer to these as `${…}`.
- **`hub/hub.json`**: in its own folder, the only one the hub container mounts (read-only), so it never sees `.env` (T-017; render deletes a `hub.json` left next to `site.toml` by older versions). Core version, site name, the machine's short hostname (for the hub's admin page), the dock order, and per enabled module (in dependency order) its id, name, version, kind, `provides`, non-secret settings with defaults filled in, and hub part: `{mode: "builtin", entry, api_aliases}` or `{mode: "service", url, panels}` (url port filled in).

## site.toml

```toml
[site]
name = "brook"
data_dir = "/srv/corner"         # optional; default: the folder site.toml is in
compose_project = "corner"       # optional; Clarence keeps "entertainment"

[core]                           # the core services' settings (core/module.toml); all optional
media_dir = "/srv/media"
hub_port = 80
min_free_gb = 10                 # corner up refuses below this much free space

[modules.tv-samsung]             # a table turns the module on
tv.host = "192.168.1.20"
tv.inputs = { box = 1, wii = 2 } # a `map` setting

[modules.games-ps3]
enabled = false                  # keeps the answers, module off
```

Rules the checks enforce:
- Unknown keys, modules or settings are errors (typos never pass silently).
- **Secrets** (`type = "secret"` or `scope = "secret"`) go only in the install's `.env` under their `CORNER_…` name; one in `site.toml` is an error, and they never reach `corner.env` or `hub.json`. A secret with `generate = "token"` (an app's API key, T-024) is made by `corner render`/`up` the first time it's missing (32 hex characters) and never replaced, so the app gets it on its first start and corner always knows it.

## Setup steps (`[[setup]]`, T-024)

`corner up` runs each enabled module's steps after its services are healthy: modules in dependency order, steps in `module.toml` order. A step is a Python script in the module folder (`run = "setup/10_x.py"`), run as the install's user, never as root (D-022: a step with `root = true` is skipped and reported). It gets `corner.env` (non-secret settings) in its environment, but from the install's `.env` only its own module's secrets and the Jellyfin API key (no other module's secrets, no Kuma login), plus `CORNER_MODULE` and `CORNER_STEP`, and can `from corner import setupkit as kit` (`kit.setting`, `kit.local_url`, `kit.request`, `kit.wait_until`, `kit.jellyfin`, `kit.done/skip/fail`). Exit 0 = done, 2 = skipped (it printed what the owner has to do first, e.g. `corner logins set jellyfin`), anything else = failed. A skipped or failed step stops the rest of that module's steps; other modules carry on. Steps run on every `corner up`, so each one checks before it changes anything. A step with `interactive = "…"` runs attached to the terminal so it can ask; without one (`ssh` without `-t`) it is skipped and says so. An app or network error (`kit.HttpError`, `OSError`) ends a step with one line (`failed: …`) instead of a traceback, and an app that refuses the key (401/403) fails at once instead of being waited for. `cli/corner/setup.py` has the details; `modules/series/setup/` is a worked example.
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
