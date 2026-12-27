# Session handoff

**Last updated:** 2026-12-27

> Rules for this file (assistant):
> - A short summary of the **project** for whoever comes next, whatever their task. Rewrite it; it isn't a log. Limit: 8 KB.
> - Where a **task** stands goes in `docs/tasks/T-NNN.md`. What's next comes from `bash scripts/next-task.sh`. Don't repeat either here.
> - Use absolute dates, PR numbers and commit SHAs. The owner's decisions go in the decision register, in their words.

## First thing next session

1. Say "pick up" (Claude Code: `/pickup`). `bash scripts/next-task.sh` names the task.

## Where the project stands

- **Phase 1**, core and media on the owner's own install, brook. Its gate is a week of use, with an update and a rollback that both worked ([roadmap](../docs/roadmap.md)).
- **brook runs `v0.1.0-rc.11`** since 2026-12-25: core services, `series`, `movies`, `anime`, `downloads`, the hub's Home view and nightly backups. All 10 containers were healthy on 2026-12-27.
- **Merged but in no release yet:** sign-in for the download apps (T-046, `5079198`).
- **Installed on brook outside a release:** Docker's wait for DNS at boot (T-055). It hasn't been through a reboot yet.
- **Clarence is live and read-only for us** (R-004, R-005). Its owner is not technical and never needs a terminal from Phase 2 on (D-009).
- **The owner runs every sudo command** (R-006). Anything on brook needs their go (R-002).
- **This repo is public:** no household details, logins or tokens in it.
- **Machines:** what works where is in [environment.md](environment.md). `imac-server` is for development only and has no containers for `dev`.

## Archive

- [Handoff through 2026-12-25](../docs/archive/2026-12-25-handoff.md), with the last two session blocks and links to the older session notes
