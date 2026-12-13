# Decision register

One row per decision. This is the project's memory of *why*. Read it at the start of every session; check it before suggesting anything that might contradict a past choice.

## How to use

- **Status:** `Open` (needs deciding) · `Proposed` (assistant's recommendation, not yet accepted) · `Accepted` · `Deferred` (on purpose, with a revisit trigger) · `Superseded by D-NNN` · `Amended` (keep the old text and add the amendment with its date).
- **Proposed is not permission.** Don't build on a decision until it's `Accepted`.
- **Owner's words:** record a short quote of what the owner said when deciding, with the date.
- **Consequences:** what the choice results in. What it enables, what it rules out, its cost to reverse, and which phases or files it affects.
- **Revisit when:** the concrete trigger that should reopen it (for example "a second user signs up", "the free tier runs out").
- Big or hard-to-reverse decisions also get an ADR in `adrs/`; link it in the last column.
- Never delete a row. Supersede or amend it.

The starter decisions below come up in most projects. Options and what each results in are in [process/starter-decisions.md](process/starter-decisions.md). Decide them at the bootstrap session; drop any that don't apply and add the ones this project needs.

## Register

| ID | Decision | Status | Chosen option | Owner's words (date) | Consequences | Revisit when | ADR / link |
|---|---|---|---|---|---|---|---|
| D-001 | Stack: language, framework, main libraries | Open | | | | | [starter](process/starter-decisions.md#d-001) |
| D-002 | Where it runs: hosting, deployment, environments | Open | | | | | [starter](process/starter-decisions.md#d-002) |
| D-003 | Data: what is stored, where, and who owns it | Open | | | | | [starter](process/starter-decisions.md#d-003) |
| D-004 | Repo layout: one repo or several | Proposed | One repo | | | | [starter](process/starter-decisions.md#d-004) |
| D-005 | Testing strategy | Open | | | | | [starter](process/starter-decisions.md#d-005) |
| D-006 | Where work items are tracked | Proposed | `docs/tracker.md` is canonical | | | | [starter](process/starter-decisions.md#d-006) |
| D-007 | Budget and paid services | Proposed | Free tiers only | | | | [starter](process/starter-decisions.md#d-007) |
| D-008 | Visibility and licence (private, public, client-owned) | Open | | | | | [starter](process/starter-decisions.md#d-008) |
| D-009 | Who takes it over, if anyone (handover audience) | Deferred | decide before the release phase | | | Before the last phase | [starter](process/starter-decisions.md#d-009) |
