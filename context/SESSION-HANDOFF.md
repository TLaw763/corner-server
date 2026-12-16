# Session handoff

**Last updated:** 2026-12-16 · **Latest session:** 2026-12-16 T-004 CLI, T-005 hub, T-006 image, D-019 (fedora)

> Rules for this file (assistant):
> - **First thing next session** always holds concrete, ordered steps (file, command, decision), never "continue the work".
> - Session blocks go newest first. Keep only the latest **two** here; move older ones to `docs/session-notes/YYYY-MM-DD-<topic>.md` and add a link under **Archive**.
> - Use absolute dates, PR numbers and commit SHAs. Record the owner's decisions in their own words (short quotes) *and* in the decision register.
> - Mark each item as **verified**, **not verified (why)** or **not done**.

## First thing next session

1. PR #5 T-006 (hub image + release workflow): check `gh pr view 5 -R TLaw763/corner-server --json state,mergeCommit`. If merged, record the SHA in the tracker (T-006 → Done once a test tag has passed).
2. Test tag, only with the owner's OK: `git switch main && git pull --ff-only && git tag -a v0.1.0-rc.1 -m "corner-server 0.1.0-rc.1 (test)" && git push origin v0.1.0-rc.1`. Then `gh run list -R TLaw763/corner-server --workflow Release -L 1`: both jobs green, and the package `corner-hub` shows as Private at https://github.com/TLaw763?tab=packages. That closes the Phase 0 "pullable image" gate.
3. Then: T-015 service modules (plan first), or Phase 1 start (hub service in compose with T-017, GHCR read token on brook). Phase 0 gate still needs the owner's T-002 inventory review and D-005.
4. Ask the owner whether brook's backlight goes fully dark after 60 s (T-016).
5. T-012 only when the owner has a network cable.

## Sessions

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

### 2026-12-16: brook install (fedora)

**Shipped**
- `cbff7ac` (main): T-007 brook chosen, `docs/install/01-debian.md`.
- PR #1 `feat/T-011-core-host`: `core/host/setup.sh`, `core/host/network-to-nm.sh`, `hardware/imac/setup.sh`, `docs/install/02-host.md`, CI shell job (bash -n + `shellcheck -S warning`), R-006, brook in `context/environment.md`. CI green; owner merged 2026-12-16 19:37 UTC as `331a751`.

**Verified**
- Debian 13 installed on brook (iMac11,2, Wi-Fi 192.168.10.123), `ssh brook` with key `~/.ssh/id_ed25519_brook`, user `enigmic`.
- setup.sh all steps on brook (owner ran it): log ends `done`, no errors; `Hello from Docker!` (Docker 29.10.2, Compose v5.8.1); sleep.target masked; avahi/docker/tailscaled active; ufw active with SSH+mDNS from private ranges; `brook.local` resolves from the laptop; `/srv/corner` owned by enigmic; Tailscale 1.106.6 logged out.
- hardware/imac on brook: service enabled, last run `Result=success`.

**Not verified**
- Register 0xA4 value read back (needs root; the script checks it and fails otherwise) and the real pull-the-plug test.
- network-to-nm.sh never run (T-012, owner waits for a cable).

**Owner decisions**
- D-011: "implement the corner implementation on the i3 imac"; "The device can be called brook"; Wi-Fi for now ("can we use wifi for now?").
- R-006: "All sudo commands need to go through me, ALWAYS".
- T-012: "hold off on 1 until i get a cable".
- ADR-0003: "Approve"; root steps: "Show me the command" (D-018). Drive for media: "I'll manage that".
- brook downloads route (A: wait for modules, B: by-hand stack now, adopt later) offered; owner said "Lets review ADR-0003 first then" — not decided, ask before T-004 if it matters.

**Also this session**
- ADR-0003 walked through and Accepted; D-018 recorded (`9e0b20e`).
- `http://brook.local` "unreachable" in the browser: expected, nothing listens but SSH until the hub exists (checked: only :22, no containers).

**Notes**
- brook fans idle at ~1000-1200 RPM: no fan fix needed (unlike Clarence).
- Fresh Debian has no rsync: files go over with `tar | ssh` (install 02 §1).

## Archive
- [2026-12-13 bootstrap](../docs/session-notes/2026-12-13-bootstrap.md)
