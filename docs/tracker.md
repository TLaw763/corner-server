# Tracker

Every work item lives here. The handoff points to items by ID and doesn't repeat them.

## How to use

- **ID:** `T-NNN`, never reused.
- **Type:** `feat` · `fix` · `spike` (research or prototype) · `docs` · `build` · `test` · `chore` · `decision` (an item whose output is a register entry).
- **Priority:** `P0` (blocks everything) · `P1` (this phase) · `P2` (next) · `P3` (someday).
- **Status:** `todo` · `in progress` · `blocked` (say on what) · `review` (PR open) · `owner-test` (waiting for the owner to check it) · `done`.
- **Who:** `AI` (the assistant can do it alone) · `Owner` (needs the owner: a decision, a manual check, accounts, money) · `Both`.
- **Link:** PR, D-number, or phase doc.
- When an item is done, move it to **Done** with the date and the merged PR or SHA.
- New ideas go in **Inbox / ideas** until they're triaged into a priority. Triaging is quick; ask the owner during `/whats-next` if it's unclear.

## Active

| ID | Item | Type | Pri | Status | Who | Link | Notes |
|---|---|---|---|---|---|---|---|
| T-002 | Clarence feature inventory → `docs/inventory.md`: each feature, target module, API paths, DB tables, host units, household values to turn into settings | spike | P0 | owner-test | Both | D-010, [inventory](inventory.md) | written 2026-12-13 from media-imac `ede9bfc`; owner reviews |
| T-005 | Hub shell skeleton: module registry from `hub.json`, `/api/m/<module>`, one sample module; typecheck + build in CI | feat | P1 | review | AI | D-001, [plan](phases/T-005-hub-shell-plan.md) | plan Approved 2026-12-16 with D-019 in mind (built-in modules only; registry leaves room for `mode = "service"`) |
| T-015 | Installable service modules (D-019): `corner module install <folder\|zip>` into the install's modules folder, `[hub] mode = "service"` in the contract + validator, hub proxy `/api/m/<id>/…` → module container, framed panels with theme tokens, sample plugin; slice plan first | feat | P1 | todo | AI | D-019 | after T-005 |
| T-016 | Screen blank on the iMac profile (as on Clarence): `consoleblank=60` via a GRUB drop-in in `hardware/imac/setup.sh` | feat | P1 | review | Both | owner 2026-12-16 | owner runs setup.sh on brook (R-006) |
| T-006 | Release workflow: build hub image to private GHCR on tag | build | P1 | todo | Both | D-002 | first tag needs owner OK |
| T-012 | Run `core/host/network-to-nm.sh` on brook (Wi-Fi → NetworkManager), then plug in Ethernet | chore | P2 | blocked | Owner | [install 02 §3](install/02-host.md) | 2026-12-16 owner: "hold off on 1 until i get a cable" — waits for a network cable |

## Inbox / ideas

| ID | Idea | Raised (date, by) | Notes |
|---|---|---|---|

## Done

| ID | Item | Done (date) | PR / SHA |
|---|---|---|---|
| T-004 | `corner` CLI: check, render, modules; example sites; 41 unit tests; CI renders + `docker compose config` | 2026-12-16 | PR #2, 50f2fec |
| T-003 | Module contract: `module.toml` (ADR-0003 Accepted) | 2026-12-16 | main |
| T-009 | Storefront design (ADR-0003 §4 Accepted) | 2026-12-16 | main |
| T-010 | Setup wizard design (ADR-0003 §2-3 Accepted, root steps D-018) | 2026-12-16 | main |
| T-007 | Owner's Debian iMac chosen and installed: brook (i3 iMac11,2), Debian 13 | 2026-12-16 | cbff7ac |
| T-011 | Host setup on brook: setup.sh all steps + hardware/imac power-on service (verified 2026-12-16) | 2026-12-16 | PR #1, 331a751 |
| T-008 | Kit rules R-001 to R-003 confirmed | 2026-12-13 | main |
| T-001 | Bootstrap: scope, starter decisions D-001 to D-014, architecture, roadmap | 2026-12-13 | main |
