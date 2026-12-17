# Session handoff

**Last updated:** 2026-12-17 · **Latest session:** 2026-12-17 T-015 done, Phase 0 accepted, Phase 1 plan approved, T-020 PR #8 green (fedora)

> Rules for this file (assistant):
> - **First thing next session** always holds concrete, ordered steps (file, command, decision), never "continue the work".
> - Session blocks go newest first. Keep only the latest **two** here; move older ones to `docs/session-notes/YYYY-MM-DD-<topic>.md` and add a link under **Archive**.
> - Use absolute dates, PR numbers and commit SHAs. Record the owner's decisions in their own words (short quotes) *and* in the decision register.
> - Mark each item as **verified**, **not verified (why)** or **not done**.

## First thing next session

1. T-020 merged 2026-12-17 18:23 UTC as `1005cdf` ("Merge done"). The owner still has to run `docs/install/03-core.md` on brook (checked 2026-12-17: `/srv/media` not made yet); ask for the results and record them in PR #8, here and the tracker (T-020 owner-test → done).
2. T-021 built: PR #9 (branch `feat/T-021-storage`, head aa3503c), CI green, `/code-review medium` 5 findings all fixed. Waiting on the owner's merge: `gh pr merge 9 --squash --delete-branch -R TLaw763/corner-server`. After merge: record the SHA in the tracker (T-021 → owner-test), then the owner runs `docs/install/04-storage.md` on brook after install 03 (checklist in PR #9). Not verified: the Samba step on a real machine (CI checks only its config with testparm).
3. Ask the owner to confirm package `corner-hub` is **Private** on GitHub (Packages tab): the gh token here lacks `read:packages`.
4. T-018 (any time): GitHub Actions off Node 20 (release run warned).
5. T-012 only when the owner has a network cable.

## Sessions

### 2026-12-17 (later): T-015 PR B hub proxy (fedora)

**Shipped**
- `b0e90c6` on the PR branch: two lessons committed (mergeability check before merge commands; gh lacks `read:packages`).
- PR #7 `feat/T-015b-hub-proxy`, owner merged 2026-12-17 16:57 UTC as `4650c50` ("Merge done"): hub proxy `/m/<id>/…` → plugin `/…`, `/api/m/<id>/…` → plugin `/api/…` (`hub/src/core/proxy.ts`); sandboxed panel frames (`hub/src/app/frame.tsx`); `GET /api/theme.css` (`hub/src/core/theme.ts`); health lists `services`; `scripts/ci-plugin-proxy.sh` in the CI hub job (Docker); plugin guide corrected (API path) and extended; plan "PR B as built". Tracker T-015 → Done.

**Verified**
- Local: build + typecheck clean (Next 16.5.2, Node 22.23.4); Vitest 86/86; Python 78/78 (`cli/` unchanged); `ci-hub-smoke.sh` 17/17; `ci-plugin-proxy.sh` 36/36 with `PLUGIN_RUNNER=python`, back-to-back runs, ports freed.
- CI (run 50106290746): all jobs green; proxy check ran with Docker, 36/36.
- `/code-review medium`: 8 findings (chunked bodies, double prefix on redirects, wrong API X-Forwarded-Prefix, slow uploads hitting the timeout, built-in HEAD/OPTIONS lost, `panels` not a list crashing the hub, `..` panel paths, deny-list response headers). All fixed in the second commit, listed in a PR #7 comment.

**Not verified**
- No real browser: sandbox, resize and the `Origin: null` fetch were checked by headers only.
- The hub reaching a plugin by service name in compose (Phase 1; the hub isn't in compose yet). Owner checklist in PR #7 for brook after Phase 1.

- Later the same session: Phase 0 gate record `docs/phases/00-phase-gate.md`; D-005 Accepted (`6477135`); Phase 1 plan `docs/phases/01-core-media-plan.md` (9 slices, T-020..T-028; approved `fec341c`).
- PR #8 `feat/T-020-core-compose` (CI green, mergeable, waits for the owner): core module `core/module.toml` + `core/compose.yml` (hub from GHCR, Jellyfin 10.11.11, Homepage v1.13.2, Uptime Kuma 2.5.13, all from GHCR), `[core]` in site.toml, `hub/hub.json` folder (T-017), Homepage tiles, `corner up/down/status`, CI `core` job (`scripts/ci-core-up.sh`, 17 checks with real containers), `docs/install/03-core.md`. Review: 3 findings fixed (down orphans, broken core dropped silently, symlinked data_dir).
- T-020 verified: Python 100/100 (laptop; 98/98 on brook before the review fixes, from a /tmp copy, removed); `ci-render-examples.sh` 15/15 on brook (render + config only); CI core job 17/17 (all five services healthy, hub reaches the plugin by service name, hub sees only hub.json and can't write, apps write as the user, second `up` fine, `down` leaves nothing). Not verified: the GHCR pull of 0.1.0-rc.1 on brook (needs the owner's token) and anything run on brook itself.

**Owner decisions**
- PR #7 merged: "Merge done".
- T-002 inventory: "inventory OK". Phase 0 gate accepted with carry-overs (`docs/phases/00-phase-gate.md`).
- Phase 1 plan: "looks good proceed :)" (2026-12-17).
- PR #8 merged: "Merge done". Storage: "use the system disk, if there is a new drive I will let you know." → D-020.
- D-005 testing strategy, option A (layers 1+2 in CI = verified; brook checklists; no browser tests yet): "We can proceed with your recomendation." Recorded in the register and `docs/process/testing-and-verification.md`.

**Notes**
- A test script's exit trap under `set -e` stopped early (a false `[[ … ]] &&` at the end of a function) and left the hub running; the next runs silently tested the old build. Fixed with plain ifs and a "port already in use" guard (gotchas).
- Node's fetch refuses the `Expect` header, so curl uploads over 1 MB failed until the proxy dropped it.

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

## Archive
- [2026-12-16 corner CLI](../docs/session-notes/2026-12-16-corner-cli.md)
- [2026-12-16 brook install](../docs/session-notes/2026-12-16-brook-install.md)
- [2026-12-13 bootstrap](../docs/session-notes/2026-12-13-bootstrap.md)
