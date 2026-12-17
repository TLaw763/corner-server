# Session notes: 2026-12-16 T-004 corner CLI (fedora)

Moved from `context/SESSION-HANDOFF.md`.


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
