# Session handoff

**Last updated:** 2026-12-16 · **Latest session:** 2026-12-16 T-004 corner CLI (fedora)

> Rules for this file (assistant):
> - **First thing next session** always holds concrete, ordered steps (file, command, decision), never "continue the work".
> - Session blocks go newest first. Keep only the latest **two** here; move older ones to `docs/session-notes/YYYY-MM-DD-<topic>.md` and add a link under **Archive**.
> - Use absolute dates, PR numbers and commit SHAs. Record the owner's decisions in their own words (short quotes) *and* in the decision register.
> - Mark each item as **verified**, **not verified (why)** or **not done**.

## First thing next session

1. T-005 hub shell: plan in `docs/phases/T-005-hub-shell-plan.md` (Proposed 2026-12-16). If the owner has OK'd it, `git switch main && git pull --ff-only && git switch -c feat/T-005-hub-shell` and build it; otherwise ask for the OK first.
2. Ask the owner, briefly: inventory review (T-002), accept D-005 testing (T-004 and the T-005 plan already follow it), brook downloads route A/B (not decided).
3. T-012 only when the owner has a network cable: `ssh -t brook sudo corner-server/core/host/network-to-nm.sh` (owner runs it, R-006), then check `/var/log/corner/network-to-nm.log` for `RESULT: switched`.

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
- none this session ("pick up from last session for the brook server and implement t-004"; "merge done you can proceed").
- T-005 slice plan written (`docs/phases/T-005-hub-shell-plan.md`), waiting for the owner's OK.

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
