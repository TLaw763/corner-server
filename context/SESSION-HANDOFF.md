# Session handoff

**Last updated:** 2026-12-17 · **Latest session:** 2026-12-17 T-015 plan + PR A, #5/#6 merged, v0.1.0-rc.1 released (fedora)

> Rules for this file (assistant):
> - **First thing next session** always holds concrete, ordered steps (file, command, decision), never "continue the work".
> - Session blocks go newest first. Keep only the latest **two** here; move older ones to `docs/session-notes/YYYY-MM-DD-<topic>.md` and add a link under **Archive**.
> - Use absolute dates, PR numbers and commit SHAs. Record the owner's decisions in their own words (short quotes) *and* in the decision register.
> - Mark each item as **verified**, **not verified (why)** or **not done**.

## First thing next session

1. T-015 PR B: `git switch main && git pull --ff-only && git switch -c feat/T-015b-hub-proxy`; follow `docs/phases/T-015-service-modules-plan.md` (PR B): hub proxy `/m/<id>/…` + `/api/m/<id>/…`, sandboxed frames, `/api/theme.css`, CI smoke with the running example plugin. PR #5 and #6 are both on main.
2. Ask the owner to confirm package `corner-hub` is **Private** on GitHub (Packages tab): the gh token here lacks `read:packages`, so it wasn't checked.
3. Small follow-up PR (any time): bump `actions/checkout@v4` / `actions/setup-python@v5` off Node 20 (release run warned).
4. Phase 0 gate still needs the owner: T-002 inventory review, D-005.
5. T-012 only when the owner has a network cable.

## Sessions

### 2026-12-17: T-015 plan and PR A plugin installs (fedora)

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

### 2026-12-16: T-004 corner CLI (fedora)

**Shipped**
- PR #2 `feat/T-004-corner-cli`, CI green at `380fd47`, owner merged 2026-12-16 20:06 UTC as `50f2fec`: `cli/corner/` (Python 3.11+ stdlib) with `check`, `render`, `modules`; `cli/bin/corner`; `VERSION` 0.1.0; `sites/examples/` (two sites, two example modules); `hardware/imac/module.toml` (root step, D-018); CI job `corner` (unit tests on Python 3.11 + `scripts/ci-render-examples.sh`); `cli/README.md`, architecture, environment.

**Verified**
- 41 unit tests pass locally (Python 3.15.2) and in CI (3.11).
- CI renders both example sites and checks Compose v5.1.3's own view: the right services per site (disabled module left out), `'` and `$` kept literally, port/list/data-path settings arrive.
- `/code-review medium` found 8 issues; all fixed in `a2a42eb`, each with a regression test.

**Not verified**
- Not run on brook yet (no checkout there); no containers started (render only).

**Design choices made (not owner decisions; within ADR-0003)**
- `compose.generated.yml` uses Compose `include` of each module's own file instead of merging YAML (keeps the CLI stdlib-only); settings reach compose as `CORNER_<MODULE>__<KEY>` in `corner.env`; start with `docker compose --env-file corner.env -f compose.generated.yml up -d`.
- A `[modules.<id>]` table turns a module on; `enabled = false` keeps answers but turns it off.
- render needs the data folder to exist and creates an empty 0600 `.env` there if missing.

**Owner decisions**
- T-004 merged by the owner ("merge done you can proceed").
- D-019 plugins: asked "Is there a way to build a module, then install it on the hub site? kinda like wordpress plugins?"; chose hybrid: "We can go with your recomendation as it look like that would be the safest for clarence." Recorded in the register, ADR-0001 and ADR-0003 amended (`6e21e2d`); T-015 added. T-005 plan approved with it.
- Screen blank: "can we do the same screen dimming that we done on the imac server?" → T-016.

**Later the same session**
- PR #3 T-016 (`feat/T-016-imac-screen-blank`): `hardware/imac/setup.sh` adds `consoleblank=60` through `/etc/default/grub.d/corner-consoleblank.cfg` (as on Clarence, media-imac docs/01), applied now with `setterm`; `BLANK_SECONDS` override; `--remove`. CI green (one stuck job status fixed by a re-run). brook checked read-only: `consoleblank` was 0. Not run on brook (needs sudo, R-006).
- PR #4 T-005 (`feat/T-005-hub-shell`): hub in `hub/` (Next.js 16.5.2, React 19.3.1); repo root is now an npm workspace so module hub code in `modules/<id>/hub` resolves `react` (Turbopack doesn't resolve outside its root); `corner hub-registry` writes the committed registry. Verified: build + typecheck clean, Vitest 20/20, Python 46/46, smoke 17/17 locally; code review found 3 issues, fixed in `25998e2`. CI green; owner merged 2026-12-16 20:50 UTC: PR #4 `db2f76a`, PR #3 `323accb`. On brook: grub.d drop-in present, `consoleblank` = 60, power-on service enabled (checked read-only).
- PR #5 T-006 (`build/T-006-release-workflow`): `hub/Dockerfile` (node:22-slim, non-root, read-only code, healthcheck), `release.yml` on `v*` tags (tag must match VERSION and be on main; `latest`/`x.y` only forward; pull by digest + `scripts/ci-image-check.sh`), `image.yml` on PRs touching the build. Verified: local Podman build + 6/6 checks; CI Docker build + 6/6 at `25fafb1`. First CI run hit a Docker Hub 429 → no setup-buildx, node base from `public.ecr.aws/docker/library` in CI. Code review: 3 findings fixed; T-017 added (hub.json in its own folder). Not verified until a tag: GHCR push, pull, package visibility.

## Archive
- [2026-12-16 brook install](../docs/session-notes/2026-12-16-brook-install.md)
- [2026-12-13 bootstrap](../docs/session-notes/2026-12-13-bootstrap.md)
