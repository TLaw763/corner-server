# Session handoff

**Last updated:** 2026-12-16 · **Latest session:** 2026-12-16 brook install (fedora)

> Rules for this file (assistant):
> - **First thing next session** always holds concrete, ordered steps (file, command, decision), never "continue the work".
> - Session blocks go newest first. Keep only the latest **two** here; move older ones to `docs/session-notes/YYYY-MM-DD-<topic>.md` and add a link under **Archive**.
> - Use absolute dates, PR numbers and commit SHAs. Record the owner's decisions in their own words (short quotes) *and* in the decision register.
> - Mark each item as **verified**, **not verified (why)** or **not done**.

## First thing next session

1. Start T-004 (owner agreed 2026-12-16 to start it in this new session): `git switch main && git pull --ff-only && git switch -c feat/T-004-corner-cli`. Build `cli/corner` (Python 3 stdlib; Python 3.11+ for `tomllib`): parse `site.toml`, load `modules/*/module.toml` per ADR-0003 §1-2 (incl. `root = true` steps, D-018), validate settings against the schema, resolve requires/provides/conflicts, render `compose.generated.yml` + `hub.json`; two sample sites in `sites/examples/`; `unittest` tests; extend `.github/workflows/ci.yml` with a Python job and `docker compose config` on the renders. Slice plan first if it looks bigger than a day (AGENTS.md §5).
2. Ask the owner, briefly: inventory review (T-002), D-005 testing (Proposed), and brook downloads route A (modules) / B (by-hand stack now, `corner adopt` later): not decided.
3. T-012 only when the owner has a network cable: `ssh -t brook sudo corner-server/core/host/network-to-nm.sh` (owner runs it, R-006), then check `/var/log/corner/network-to-nm.log` for `RESULT: switched`.

## Sessions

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

### 2026-12-13: bootstrap (fedora)

**Shipped**
- Repo created (private TLaw763/corner-server), project kit, registered in the project registry.
- Scope, decisions D-001 to D-014, ADR-0001/0002, architecture, roadmap, tracker (commits on `main`).

**Verified**
- Clarence read-only look: 12 containers up, live compose identical to media-imac `compose/docker-compose.yml` at 580ec5c.

**Not verified**
- Nothing built yet.

**Owner decisions** (also in the register)
- D-010: chose "Hybrid" after asking how a rewrite would affect Clarence.
- D-011/D-014: "the other server will also be an imac that is also running debian os just like how clarence is setup".
- D-012 deferred, R-004: "get the project to a place that clarence corner can start migrations without interrupting the existing setup… as little friction for them as possible".
- D-013: manual update. D-002: prebuilt image. D-008: private, the two of them. Clarence's owner has agreed to the migration.

**Later the same session**
- T-002 inventory written (`docs/inventory.md`, from media-imac `ede9bfc`): not yet reviewed by the owner.
- Rules R-001 to R-003 confirmed: "keep the default rules".
- D-015: "private storefront for now, design it to go public later". D-016 setup wizard: "Would it be possible to include a setup wizard for the module setups?"

- D-017: "can we have it do a network scan and pre fill the questions with the default setup suggestions. the terminal version is perfect."
- ADR-0003 written (Proposed): module.toml, settings schema → hub wizard + `corner setup`, `corner scan`, packs + private catalog `TLaw763/corner-packs` (not created), host bridge. Not reviewed yet.
- Owner: "I will confirm the other items once I get home."

**Open / next**
- Owner review of inventory + ADR-0003, T-007, D-005; then T-004.

## Archive
- _none yet_
