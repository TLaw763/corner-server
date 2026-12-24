# Roadmap

Phases run in order. A phase ends when its **exit gate** is met and the owner accepts it (evidence via `templates/phase-gate.md` in `phases/`). Skipping ahead is recorded as a decision.

## Phase 0: Foundations and spikes
**Goal:** prove the module system and release path work before porting features.
- Clarence feature inventory (T-002): every feature → module, API paths, DB tables, host units, household values
- Module contract `module.toml` (T-003)
- `corner render` for sample sites + unit tests + CI layer 1 (T-004)
- Hub shell skeleton loading modules from `hub.json` (T-005)
- Release workflow: hub image to GHCR on a tag (T-006)

**Exit gate:** a sample site with two modules renders a valid compose file and a hub that shows only those modules; a test tag produces a pullable image; inventory reviewed by the owner.

**Status:** met and accepted 2026-12-17, with carry-overs ([gate record](phases/00-phase-gate.md)).

## Phase 1: Core + media on the owner's iMac
**Goal:** the owner's own Debian iMac runs corner-server for real.
- Core: host setup, optional storage pool, Jellyfin, hub shell (login, theme, admin), Homepage, Kuma
- Modules: `series`, `movies`, `anime`, `downloads`, `jellyfin-theme`, hardware profile
- Install from blank Debian, `corner update` with the hub Update button, backup and rollback

**Exit gate:** the owner uses their install for a week; an update and a rollback both worked on it.

## Phase 2: Remaining modules and Clarence readiness
**Goal:** everything Clarence does exists as modules, and adopting Clarence is rehearsed.
- Modules: `games-search`, `games-wii`, `games-ps3`, `games-switch`, `tv-samsung`, `launcher-android-tv`, `reading` (manga/manhwa with our own reader, D-026, [plan](phases/T-034-reading-plan.md))
- `corner adopt` dry run against a copy of Clarence's config on the owner's iMac; parity checklist all green
- D-012 decided (how Clarence sends changes)

**Exit gate:** the owner says "go" for Clarence (R-004).

## Phase 3: Clarence migration
**Goal:** Clarence runs on corner-server with no interruption for its owner.
- Module by module, each with a rollback; hub switch last
- Clarence's owner updates with one button

**Exit gate:** Clarence's owner confirms everything works as before; one update shipped from each install.

## Phase 4: Hardening and handover
- Handover docs for a non-developer owner and their assistant (D-009); clean-room check
- Changelog per release; restore drill
