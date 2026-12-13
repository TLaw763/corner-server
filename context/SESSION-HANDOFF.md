# Session handoff

**Last updated:** 2026-12-13 · **Latest session:** 2026-12-13 bootstrap (fedora)

> Rules for this file (assistant):
> - **First thing next session** always holds concrete, ordered steps (file, command, decision), never "continue the work".
> - Session blocks go newest first. Keep only the latest **two** here; move older ones to `docs/session-notes/YYYY-MM-DD-<topic>.md` and add a link under **Archive**.
> - Use absolute dates, PR numbers and commit SHAs. Record the owner's decisions in their own words (short quotes) *and* in the decision register.
> - Mark each item as **verified**, **not verified (why)** or **not done**.

## First thing next session

1. Ask the owner for their review of `docs/inventory.md` (T-002), T-007 (which Debian iMac) and D-005 (testing, Proposed).
2. T-003 + T-009 + T-010 together as ADR-0003 on branch `docs/T-003-module-contract`: `module.toml` (services, dependencies, migrations, host units), the settings schema that drives the setup wizard (D-016), and the pack format for the private, public-ready storefront (D-015). Owner approves before any code.
3. Then T-004 (`corner` CLI skeleton) and T-005 (hub shell skeleton).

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

**Open / next**
- Owner review of the inventory, T-007, D-005; then ADR-0003 (T-003/T-009/T-010).

## Archive
- _none yet_
