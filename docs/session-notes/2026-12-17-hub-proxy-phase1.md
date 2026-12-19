# Session notes: 2026-12-17 (later) T-015 PR B hub proxy, Phase 1 plan

## 2026-12-17 (later): T-015 PR B hub proxy (fedora)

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

