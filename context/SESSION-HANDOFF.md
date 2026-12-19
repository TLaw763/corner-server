# Session handoff

**Last updated:** 2026-12-20 · **Latest session:** 2026-12-19/20 T-023 hub look + themes (PR #14–#18), v0.1.0-rc.3 on brook (fedora)

> Rules for this file (assistant):
> - **First thing next session** always holds concrete, ordered steps (file, command, decision), never "continue the work".
> - Session blocks go newest first. Keep only the latest **two** here; move older ones to `docs/session-notes/YYYY-MM-DD-<topic>.md` and add a link under **Archive**.
> - Use absolute dates, PR numbers and commit SHAs. Record the owner's decisions in their own words (short quotes) *and* in the decision register.
> - Mark each item as **verified**, **not verified (why)** or **not done**.

## First thing next session

1. **T-024 is in progress** (plan approved 2026-12-20: [T-024 plan](../docs/phases/T-024-series-movies-plan.md), D-024, D-025). Check `gh pr list` for PR A (`feat/T-024-setup-steps`: `corner up` runs `[[setup]]` steps, *arr API keys in `.env`, `corner logins set jellyfin`). Then B (series), C (movies), D (hub panels).
2. **Kuma password (owner, still open):** change it in Kuma (Settings → Security), then `ssh -t brook .local/bin/corner logins set kuma`, then `ssh brook .local/bin/corner logins --check` (expect `login works`).
3. **PR #11 sign-in checklist** on brook (owner signed in on rc.2 and uses rc.3; tick the rest).
4. **Not checked in a real browser:** the theme editor (Copy, colour pickers, Light/Dark preview, `red;` problem, Save, Use, Export/Delete/Import) and Clarence's live mood change. Preview: `npm -w hub run build`, then the preview script pattern in `scripts/ci-hub-smoke.sh` (fake Jellyfin), sign in `ci` / `ci-pass`.
5. Any time: T-018 (Actions off Node 20). T-012 when a cable is free; T-029 when a drive is added.

## Sessions

### 2026-12-19/20: T-023 hub look, admin, themes, Clarence; rc.3 on brook (fedora)

**Shipped**
- PR #14 (`818e116`, from the previous session): layout, theme engine, "corner" theme.
- PR #15 `ef9a862`: `/admin` (admins only): core version, hub image, site and host (`site.hostname` in hub.json from `corner render`), module states (built in / plugin / on / missing / off).
- PR #16 `1700ad4`: themes in admin: pick, Copy into an editor with live preview, import/export, delete; migration core/2 (`themes`, `settings`); admin API under `/api/admin`; `isForeign` shared with sign-out.
- PR #17 `4b53a3a`: Clarence theme: canyon backdrop as six still mood pictures (`hub/public/backdrops/canyon/`), mood by clock in Auto, glass blur; contrast tuned to pass AA over the whole picture. The build copies `public/` and `.next/static` into the standalone output (local previews never had the page CSS).
- PR #18 `f735ef8`: review follow-ups (custom rows shadowed by a built-in id; select lists use system colours).
- Tag `v0.1.0-rc.3` on `4b53a3a`; release run 50542873558 green.

**Verified**
- Each PR: hub unit tests (final 175/175), `ci-hub-smoke.sh` (final 96/96), `ci-plugin-proxy.sh` 42 ok, CI all green; Podman image build + `ci-image-check.sh` (backdrops ship in the image); `/code-review` on each PR, findings fixed (#16: 2, #17: 2 after merge → #18) or recorded (#15: T-032).
- brook (2026-12-20, after the owner's update): hub `corner-hub:0.1.0-rc.3`, all 4 services healthy, `hub.json` hostname `brook`, theme.css serves "clarence".
- Headless Firefox screenshots: sign-in (night), home (golden), admin (noon); footer moved into a glass pill after one showed it unreadable on bright fog.

**Not verified**
- Theme editor and live mood switching in a real browser (First thing, step 4).

**Owner decisions**
- "start on the admin page", "start on themes in admin", "start on the clarence theme", "tag v0.1.0-rc.3 for brook".
- Not ported: Clarence's animated canvas backdrop (stills instead); offered as a later item, no answer yet.
- T-024 plan: "Start the plan" (D-024, D-025 recommendations taken).

**Notes**
- Merge commands must include `-R TLaw763/corner-server` (AGENTS §6).
- A preview restart after a rebuild hit a leftover `next-server` child on port 3080 (lesson updated).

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

## Archive
- [2026-12-19 public image, hub sign-in](../docs/session-notes/2026-12-19-public-image-hub-signin.md)
- [2026-12-17 storage, no-terminal requirement](../docs/session-notes/2026-12-17-storage-no-terminal.md)
- [2026-12-17 hub proxy, Phase 1 plan](../docs/session-notes/2026-12-17-hub-proxy-phase1.md)
- [2026-12-17 plugin installs](../docs/session-notes/2026-12-17-plugin-installs.md)
- [2026-12-16 corner CLI](../docs/session-notes/2026-12-16-corner-cli.md)
- [2026-12-16 brook install](../docs/session-notes/2026-12-16-brook-install.md)
- [2026-12-13 bootstrap](../docs/session-notes/2026-12-13-bootstrap.md)
