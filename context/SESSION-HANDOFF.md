# Session handoff

**Last updated:** 2026-12-17 (night) · **Latest session:** 2026-12-17 T-021 storage merged, no-terminal requirement for Clarence's owner, D-021 open (fedora)

> Rules for this file (assistant):
> - **First thing next session** always holds concrete, ordered steps (file, command, decision), never "continue the work".
> - Session blocks go newest first. Keep only the latest **two** here; move older ones to `docs/session-notes/YYYY-MM-DD-<topic>.md` and add a link under **Archive**.
> - Use absolute dates, PR numbers and commit SHAs. Record the owner's decisions in their own words (short quotes) *and* in the decision register.
> - Mark each item as **verified**, **not verified (why)** or **not done**.

## First thing next session

1. **Owner's input first (they said so, 2026-12-17: "there is some input from me").** Ask before anything else.
2. **D-021 decision (Proposed, `docs/decision-register.md`):** how installs get the software. Recommended A: make the hub image public (GitHub: profile → Packages → `corner-hub` → Package settings → Change visibility → Public); code repo stays private. Tell the owner again: a public GitHub package **can't be made private again** (only delete + republish under a new name). Anonymous pull of `ghcr.io/tlaw763/corner-hub:0.1.0-rc.1` returned 403 on 2026-12-17 (private). If A: record it (amend D-002, D-008), check the pull without login works, then a PR removing the GHCR login from `docs/install/03-core.md` §3, `corner doctor` (`cli/corner/doctor.py` `docker_checks`) and `docs/releases.md`.
3. **Install 03 on brook** (`docs/install/03-core.md`), parked 2026-12-17 night. Skip §3 (token) only if D-021 A is done; otherwise a 7-day classic token with only `read:packages`. Then install 04. Record results in PR #8/#9, tracker (T-020, T-021 owner-test → done) and here.
4. **T-030** (new, P1): no-terminal path for Clarence's owner. Settle before Phase 2; it also shapes T-027 (update/bridge) and T-028 (install), so do its plan before T-027. Open issue: D-018 shows root commands to the owner, which Clarence's owner can't run.
5. **Next build:** T-022 hub login with Jellyfin (slice plan for the owner's OK first). The owner was offered it 2026-12-17 and hasn't answered.
6. Any time: T-018 (Actions off Node 20). T-012 when a cable is free; T-029 when a drive is added.

## Sessions

### 2026-12-17 (night): T-021 storage, no-terminal requirement (fedora)

**Shipped**
- PR #9 `feat/T-021-storage`, owner merged 2026-12-17 as `8e71f91` ("merge done"): `[storage] media` in the module contract (ADR-0003 amended), `corner doctor` (`cli/corner/doctor.py`), `corner up` storage checks (refuses under `[core] min_free_gb` 10, warns under `warn_free_gb` 60) and media folders, `core/host/setup.sh samba` + `core/host/smb.conf` (share `media`, sambashare members, SMB2+, no guests, ufw 445 private ranges), `docs/install/04-storage.md`. Tracker T-021 → owner-test.
- Main: `1097d0e` install 03/04 call `.local/bin/corner` over ssh (brook's non-login ssh PATH lacks `~/.local/bin`; checked). `180cfec` scope + D-009 accepted (Clarence's owner not technical, no terminal from Phase 2), D-021 Proposed, T-030 added.

**Verified**
- Python 121/121 locally; on brook from a /tmp copy (removed): `ci-render-examples.sh` 15/15 and unit tests OK.
- CI run 50128275971 green: core job 27/27 with real containers (media folders made and owned by the user, `corner doctor` passes, example-web serves); shell job runs `testparm -v` on the filled-in smb.conf.
- `/code-review medium`: 5 findings, all fixed (CI site path clashing with the plugin install; doctor crashing on Docker missing or permission denied; doctor stopping on a plugin with Docker down; own ports blamed on another program; a file where a media folder belongs crashing `corner up`). Also a Jellyfin `/health` race in the CI check.

**Not verified**
- Samba step on a real machine (needs the owner's sudo). Install 03 and 04 on brook not run yet.

**Owner decisions**
- T-021 plan: "Continue the build I'll look at the install 03 later tonight". PR #9: "merge done".
- On the GHCR token: "I would like for this to be install-able by someone without coding knowledge … if this is the nitended install process, we would need to roll back and reevaluate".
- Clarence's owner: "not techinical at all … have their llm execute everything there. Once this project is built to the phase that the can start replacing clarence they should not need to interface with a terminal or any dev tools." → D-009 Accepted, product scope, T-030.
- D-021 not decided: "park this for tonight … there is some input from me".

**Notes**
- I first said making the image public was low-cost to reverse; corrected in chat: GitHub doesn't allow a public package to go private again.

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

## Archive
- [2026-12-17 plugin installs](../docs/session-notes/2026-12-17-plugin-installs.md)
- [2026-12-16 corner CLI](../docs/session-notes/2026-12-16-corner-cli.md)
- [2026-12-16 brook install](../docs/session-notes/2026-12-16-brook-install.md)
- [2026-12-13 bootstrap](../docs/session-notes/2026-12-13-bootstrap.md)
