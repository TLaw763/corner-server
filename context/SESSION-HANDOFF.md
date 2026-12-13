# Session handoff

**Last updated:** 2026-12-13 · **Latest session:** 2026-12-13 bootstrap (fedora)

> Rules for this file (assistant):
> - **First thing next session** always holds concrete, ordered steps (file, command, decision), never "continue the work".
> - Session blocks go newest first. Keep only the latest **two** here; move older ones to `docs/session-notes/YYYY-MM-DD-<topic>.md` and add a link under **Archive**.
> - Use absolute dates, PR numbers and commit SHAs. Record the owner's decisions in their own words (short quotes) *and* in the decision register.
> - Mark each item as **verified**, **not verified (why)** or **not done**.

## First thing next session

1. Ask the owner for T-007 (which Debian iMac) and T-008 (R-001 to R-003), and whether D-005 is accepted.
2. T-002: write `docs/inventory.md` from `~/Documents/[01]code-projects/media-imac` (pull first: `git -C ~/Documents/[01]code-projects/media-imac fetch clarence`; local copy was at 580ec5c on 2026-12-13) and read-only `ssh clarence` checks. One row per feature: module, API paths, DB tables, host units, household values. Owner reviews it.
3. T-003: module contract as ADR-0003, on branch `docs/T-003-module-contract` (it shapes all code).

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

**Open / next**
- T-002, T-003, T-007, T-008, D-005.

## Archive
- _none yet_
