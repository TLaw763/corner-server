# Modules

One folder per module, named by its id, with a `module.toml` (ADR-0003 §1). Modules ported from Clarence land here in Phase 1 and 2 (`docs/roadmap.md`).

```
modules/<id>/
  module.toml      id, version, requires/provides, settings schema, setup steps, [hub]
  compose.yml      services, each with profiles: ["<id>"]
  setup/           idempotent setup steps
  hub/index.tsx    built-in hub part (optional): run `cli/bin/corner hub-registry` after adding one
  README.md        what it does and what the household needs
```

## Backups
A module with a folder under `${CORNER_DATA}/apps/` needs a `[backup]` table (T-042; a unit test fails without it):
```toml
[backup]
folders = ["apps/series"]            # saved by corner backup
skip = ["apps/series/logs"]          # inside them, not saved: the app makes it again
stays = ["apps/series/MediaCover"]   # not saved, but a restore on the same machine keeps it (artwork, secrets)
```
Skipping a database also skips its `-wal` and `-shm`. Plugins can't have one yet: their containers write as other users, so their own data isn't saved.

## In this checkout
| Module | What it is |
|---|---|
| [series](series/README.md) | Sonarr: TV shows into `<media_dir>/tv`, a Jellyfin Shows library (T-024) |
| [anime](anime/README.md) | On top of series: anime in `<media_dir>/anime`, a Jellyfin Anime library, audio profiles (T-026) |

Working examples (test-only): `sites/examples/modules/`. Check a module with `cli/bin/corner modules`.
