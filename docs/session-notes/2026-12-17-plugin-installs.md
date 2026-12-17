# Session notes: 2026-12-17 T-015 plan and PR A plugin installs (fedora)

Moved from `context/SESSION-HANDOFF.md`.


**Shipped**
- `a55e9c2`, then approval commit (main): T-015 slice plan `docs/phases/T-015-service-modules-plan.md`; owner approved: "You have my approval, you can proceed."
- PR #6 `feat/T-015a-module-install` (CI green, waits for merge): `[hub] mode = "service"` contract; `corner module install|remove|check` into `<data_dir>/modules/<id>`; compose rules on Docker Compose's own JSON views (`cli/corner/compose_rules.py`); hub.json `{mode, url, panels}`; `sites/examples/modules/example-plugin`; `scripts/ci-plugin-install.sh`; `docs/modules/writing-a-plugin.md`.

- PR #5 had a `docs/tracker.md` conflict with handoff commits on main; resolved by merging main in (`8f290c0`). Owner merged #5 as `513f134` and #6 as `0a7cbb5` (2026-12-17).
- Tag `v0.1.0-rc.1` pushed on `0a7cbb5`; Release run 50102519044 green: `ghcr.io/tlaw763/corner-hub:0.1.0-rc.1` pushed, pulled back and ran; no `latest` for the rc. Tracker T-006 Done (`ddbd7b5`).

**Verified**
- 81/81 unit tests locally (Python 3.15.2), on brook (3.13.5) and in CI (3.11).
- `scripts/ci-plugin-install.sh` on brook (Compose v5.8.1, from a temp copy in /tmp, only `docker compose config`, nothing started, removed after) and in CI: example plugin installs and renders; 13 unsafe variants refused with their reason.
- `/code-review medium`: 8 findings (secret leaks via bare env entries and YAML tricks, network aliases, name clashes, enable/remove edge cases, values changing after install, service module without compose); all fixed in the second commit, listed in a PR #6 comment.

**Not verified**
- `corner-hub` package visibility (gh token lacks `read:packages`).
- No plugin container started; the hub doesn't show plugins yet (PR B). End-to-end on brook only once the hub runs there (Phase 1).

**Owner decisions**
- Next work while PR #5 waits: "T-015 plan (Recommended)".
- Test tag v0.1.0-rc.1: "Yes, after merge".
- T-016 backlight: "Yes, goes dark" (tracker updated).
- T-015 plan approved (quote above).

**Notes**
- Compose's `config --format json` inlines `env_file` and drops the key; `--no-interpolate --no-normalize` keeps it and `${…}` as written while still parsing YAML and merging include/extends: that's what the plugin variable checks use.
- brook has a stale `~/corner-server` checkout (only `core`, `hardware`); tests ran from `/tmp` copies.
