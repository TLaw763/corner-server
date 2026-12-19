# Session notes: 2026-12-17 (night), T-021 storage, no-terminal requirement

Moved from `context/SESSION-HANDOFF.md` on 2026-12-19.

## 2026-12-17 (night): T-021 storage, no-terminal requirement (fedora)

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
