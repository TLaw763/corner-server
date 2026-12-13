# ADR-0002: Install data lives in one folder outside the repo

- **Status:** Accepted
- **Date:** 2026-12-13
- **Decision register:** D-003
- **Decided by:** owner: accepted the recommendation (2026-12-13)

## Context
Each install has its own secrets, app settings, hub database and media paths. Clarence's live data sits in `/srv/apps/entertainment` and must not move during migration (R-004).

## Options considered
### A. One data folder per install, path set in `site.toml` (chosen)
- Default `/srv/corner`; Clarence keeps `/srv/apps/entertainment`.
### B. Move Clarence's data into `/srv/corner` during migration
- Cleaner, but one more risky step on a live box.

## Decision
A. The repo holds code only. The data folder holds `site.toml`, `.env`, app config volumes, the hub DB and `backups/`.

## Consequences
- **Enables:** in-place adoption of Clarence; wiping and re-cloning the repo never touches data.
- **New work it creates:** versioned hub DB migrations per module; a backup before every update; a tested restore (`corner rollback`).
- **Risks:** a failed migration on real data → backup is taken first and restore is part of the update tests.

## Revisit when
A restore fails, or a second disk layout needs data split across folders.
