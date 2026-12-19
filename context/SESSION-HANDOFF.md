# Session handoff

**Last updated:** 2026-12-19 · **Latest session:** 2026-12-19 T-033 Kuma ready (PR #12, #13), deployed on brook (fedora)

> Rules for this file (assistant):
> - **First thing next session** always holds concrete, ordered steps (file, command, decision), never "continue the work".
> - Session blocks go newest first. Keep only the latest **two** here; move older ones to `docs/session-notes/YYYY-MM-DD-<topic>.md` and add a link under **Archive**.
> - Use absolute dates, PR numbers and commit SHAs. Record the owner's decisions in their own words (short quotes) *and* in the decision register.
> - Mark each item as **verified**, **not verified (why)** or **not done**.

## First thing next session

1. **Install 04 done 2026-12-19 (verified):** `corner doctor` all good; Samba share `media` active, anonymous access refused, owner created a folder over SMB that landed as `enigmic:enigmic` 775. `/srv/media` stays empty until a media module is enabled (folders are per module). T-021 → done.
2. **Kuma password (owner):** the hand-made Kuma password is weak and was shown in a chat on 2026-12-19. Owner changes it in Kuma (Settings → Security), then `ssh -t brook .local/bin/corner logins set kuma`, then `ssh brook .local/bin/corner logins --check` (expect `login works`).
3. **PR #11 sign-in checklist** on brook (hub rc.2 is up; owner said "signed in to the hub" on 2026-12-19, so tick what that covers and run the rest).
4. **Next build:** T-023 hub look + admin skeleton (slice plan for the owner's OK first). T-031 and T-032 are planned, P2.
5. Any time: T-018 (Actions off Node 20). T-012 when a cable is free; T-029 when a drive is added.

## Sessions

### 2026-12-19 (afternoon): T-033 Uptime Kuma ready, logins hide the password (fedora)

**Shipped**
- PR #12 `feat/T-033-kuma-ready`, merged 2026-12-19 as `8b4a9be`: Kuma uses SQLite from env, `corner up` makes its admin login (random password saved to the install's `.env` first), `corner logins` / `logins set kuma` for an account made by hand (Kuma keeps only a hash), `cli/corner/kuma.py`, CI core job signs in with the saved login. Fresh-install race fixed (wait for Kuma's `info` event; `context/gotchas.md`).
- Main `b71bd87`: lessons updated.
- PR #13 `fix/T-033-logins-hide-password`, merged 2026-12-19 as `8500260`: `corner logins` and `--check` hide the password, `--check` says `login works`, `corner logins show kuma` prints it.

**Verified**
- Merged main: unit tests 129/129; corner's Kuma script against a fresh Podman Kuma 2.5.13 (check, setup, right/wrong login, second setup refused); container removed.
- brook: `corner up` → hub, Jellyfin, Homepage, Uptime Kuma all healthy; ends with the expected "run once: corner logins set kuma". Owner saved the login; owner ran `corner logins --check` after #13 was copied over: `login works … password hidden`.
- PR #13: unit tests 131/131, run on brook from a /tmp copy (removed), CI 5/5 green, `/code-review low`: no findings.

**Not verified**
- ufw rule list (needs sudo to read); port 445 answers from the laptop.

**Owner decisions**
- Kuma: "either write a script that runs as part of the install or make it part of the install wizard … avoid any highly technical setups".
- Hiding the password: "you can proceed"; PR #13 "merged and copied to brook".

**Notes**
- Before #13, `corner logins --check` printed the owner's Kuma password into the chat. It is weak; owner asked to change it (First thing, step 2).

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

## Archive
- [2026-12-17 storage, no-terminal requirement](../docs/session-notes/2026-12-17-storage-no-terminal.md)
- [2026-12-17 hub proxy, Phase 1 plan](../docs/session-notes/2026-12-17-hub-proxy-phase1.md)
- [2026-12-17 plugin installs](../docs/session-notes/2026-12-17-plugin-installs.md)
- [2026-12-16 corner CLI](../docs/session-notes/2026-12-16-corner-cli.md)
- [2026-12-16 brook install](../docs/session-notes/2026-12-16-brook-install.md)
- [2026-12-13 bootstrap](../docs/session-notes/2026-12-13-bootstrap.md)
