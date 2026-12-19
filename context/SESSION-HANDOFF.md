# Session handoff

**Last updated:** 2026-12-19 · **Latest session:** 2026-12-19 D-021/D-022 decided, PR #10 public image, PR #11 hub sign-in (fedora)

> Rules for this file (assistant):
> - **First thing next session** always holds concrete, ordered steps (file, command, decision), never "continue the work".
> - Session blocks go newest first. Keep only the latest **two** here; move older ones to `docs/session-notes/YYYY-MM-DD-<topic>.md` and add a link under **Archive**.
> - Use absolute dates, PR numbers and commit SHAs. Record the owner's decisions in their own words (short quotes) *and* in the decision register.
> - Mark each item as **verified**, **not verified (why)** or **not done**.

## First thing next session

1. **PR #10 (D-021, no GHCR login):** CI green. Owner flips the `corner-hub` package to Public (GitHub → Packages → corner-hub → Package settings → Change visibility). Then check an anonymous pull works (token from `https://ghcr.io/token?scope=repository:tlaw763/corner-hub:pull`, then the manifest of `0.1.0-rc.1` → 200; it was 403 on 2026-12-19). Only then give `gh pr merge 10 --squash --delete-branch -R TLaw763/corner-server`.
2. **PR #11 (T-022 hub sign-in):** CI green, review fixed (be7b2eb). #10 and #11 conflict in docs (`docs/install/03-core.md`, `docs/architecture.md`): after the first one merges, merge main into the other, resolve, wait for CI, then give its merge command. Check `gh pr view N --json mergeable` first.
3. **Install 03/04 on brook:** the owner was given the commands on 2026-12-19 (re-copy code, site.toml, `corner up`, then doctor + Samba). Record the results in the tracker (T-020, T-021 owner-test → done). Note: hub sign-in needs a new hub release (T-022 is not in 0.1.0-rc.1); next rc after #11 merges, with the owner's OK to tag.
4. **Next build:** T-023 hub look + admin skeleton (slice plan for the owner's OK first). T-031 (plugin gating, verifiable user headers) and T-032 (re-check sessions against Jellyfin) are planned, P2.
5. Any time: T-018 (Actions off Node 20). T-012 when a cable is free; T-029 when a drive is added.

## Sessions

### 2026-12-19: D-021 + D-022 decided, public image PR, hub sign-in (fedora)

**Shipped**
- Main: `12cd890` T-022 and T-030 plans; `82ca94c` D-022 Accepted (root steps only at install and host updates), D-018 + ADR-0003 amended, T-030 done, `docs/handover/agent-runbook.md` outline.
- PR #10 `feat/D-021-public-image` (open, green): D-021 Accepted (A, image only); `corner doctor` drops the ghcr.io login check; install 03 loses the token step (sections renumbered); D-002/D-008 amended. Main merged in to resolve the register conflict.
- PR #11 `feat/T-022-hub-login` (open, green): sign-in with Jellyfin accounts, HMAC'd sessions (`session.key`), `/state/hub.db` with numbered migrations (core/1 = Clarence's sessions table), per-username limit (2 tries, then 30 s), user headers to plugins, `scripts/fake-jellyfin.py`, real Jellyfin wizard + sign-in in the CI core job. T-031 and T-032 added.

**Verified**
- PR #10: Python tests locally; CI all 5 jobs green.
- PR #11: Vitest 129/129, `ci-hub-smoke.sh` 45/45, `ci-plugin-proxy.sh` 41/41 (python runner), `ci-image-check.sh` 9/9 on a Podman build, `ci-render-examples.sh` on brook from a /tmp copy (removed); CI all 6 jobs green, including the core job with real Jellyfin.
- `/code-review medium` on #11: 8 findings, all fixed or documented (PR comment).

**Not verified**
- Anonymous pull of the hub image (still private on 2026-12-19). Sign-in on brook (needs install 03 and a new hub release). No real-browser test of the form (D-005).

**Owner decisions**
- D-021: "You can make the repo public", clarified as "Image only".
- T-030: "you have my ok"; D-022: "go with your recommendation for root steps".
- T-022: "you have my yes here as well", then "build the login".
- Storage: "remain on the system drive" (D-020 unchanged).

**Notes**
- Plugins can't be gated by session yet: sandboxed frames don't send the hub cookie (no SameSite=None without HTTPS). Recorded in the T-022 plan "As built" and T-031.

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

## Archive
- [2026-12-17 hub proxy, Phase 1 plan](../docs/session-notes/2026-12-17-hub-proxy-phase1.md)
- [2026-12-17 plugin installs](../docs/session-notes/2026-12-17-plugin-installs.md)
- [2026-12-16 corner CLI](../docs/session-notes/2026-12-16-corner-cli.md)
- [2026-12-16 brook install](../docs/session-notes/2026-12-16-brook-install.md)
- [2026-12-13 bootstrap](../docs/session-notes/2026-12-13-bootstrap.md)
