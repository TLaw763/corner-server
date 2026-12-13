# Session handoff

**Last updated:** 2026-12-13 · **Latest session:** 2026-12-13 bootstrap (fedora)

> Rules for this file (assistant):
> - **First thing next session** always holds concrete, ordered steps (file, command, decision), never "continue the work".
> - Session blocks go newest first. Keep only the latest **two** here; move older ones to `docs/session-notes/YYYY-MM-DD-<topic>.md` and add a link under **Archive**.
> - Use absolute dates, PR numbers and commit SHAs. Record the owner's decisions in their own words (short quotes) *and* in the decision register.
> - Mark each item as **verified**, **not verified (why)** or **not done**.

## First thing next session

1. Ask the owner (they said they'd confirm at home): review of `docs/inventory.md` (T-002) and `docs/adrs/0003-module-contract-wizard-packs.md`, T-007 (which Debian iMac), D-005 (testing, Proposed). Record answers in the register/tracker; set ADR-0003 to Accepted or amend it.
2. Once ADR-0003 is accepted: T-004 on branch `feat/T-004-corner-cli` — `cli/corner` (Python stdlib): parse `site.toml`, load `module.toml` files, validate settings against the schema, resolve requires/provides, render `compose.generated.yml` + `hub.json`; sample sites in `sites/examples/`; `unittest` tests; add a CI job (Python + `docker compose config` on the renders).
3. Then T-005 (hub shell skeleton). Refresh media-imac first (`git -C ~/Documents/[01]code-projects/media-imac fetch clarence`) since Clarence keeps changing.

## Sessions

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
