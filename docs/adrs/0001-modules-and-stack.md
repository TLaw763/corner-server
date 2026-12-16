# ADR-0001: Core + modules on Clarence's stack, with features ported from Clarence

- **Status:** Accepted (amended 2026-12-16 by D-019: runtime-installed modules allowed as separate containers)
- **Date:** 2026-12-13
- **Decision register:** D-001, D-010
- **Decided by:** owner: accepted the recommended stack; chose "Hybrid" for Clarence's code (2026-12-13)

## Context
Clarence's server works but is wired to one household. The owner wants a base that other homes (first their own Debian iMac) can install with only the parts they have, and that both installs can improve. Clarence is live, its owner is not a developer, and their assistant keeps building on it.

## Options considered
### A. Fresh rewrite, Clarence code as reference only
- Results in: clean code; one big switch-over for Clarence; every feature added on Clarence meanwhile must be rebuilt; device apps and hub DB need conversion.
- Cost to reverse: high.
### B. Refactor media-imac in place
- Results in: no switch-over, but Clarence's assumptions and history carry into the base; risk of breaking the live box while refactoring.
### C. Hybrid (chosen)
- Core written fresh: module contract, `site.toml`, `corner` CLI, updater.
- Features ported from media-imac into modules, keeping API paths and DB tables, with household values turned into settings.

Stack: Next.js 16 + React 19 + TypeScript + `node:sqlite` for the hub (as on Clarence); Docker Compose profiles per module; `corner` in Python 3 standard library (Debian ships it; `tomllib` reads TOML).

## Decision
C, on Clarence's stack.

## Consequences
- **Enables:** Clarence migrates in place module by module; Clarence's assistant can keep working in familiar code.
- **Rules out:** a different framework for the hub; runtime-installed third-party plugins (modules are compiled into the hub image).
  - *Amended 2026-12-16 (D-019):* modules ported from Clarence stay compiled in, but other modules may be installed at runtime as **service modules**: their UI and API run in their own container, the hub proxies and frames them. Plugin code still never runs inside the hub process. See ADR-0003 §1 `[hub] mode`.
- **New work it creates:** feature inventory of Clarence (T-002); module contract (T-003); compatibility aliases for device-facing API paths.
- **Risks:** ported code keeps hidden household assumptions → every port is reviewed against the inventory's "household values" column.

## Revisit when
A module port turns out bigger than writing it new, or a third household needs a module the compile-in model can't handle.
