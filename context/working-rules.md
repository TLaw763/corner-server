# Working rules (from the owner)

Standing rules the owner has set. They override the defaults in `AGENTS.md` §5. The assistant adds a rule **only when the owner states or confirms it**, and asks before changing or removing one.

Format for each rule:

```
### R-NNN: <short rule>
- **Set:** YYYY-MM-DD, owner: "<their words>"
- **Why:** <the reason, if given (incident, preference, constraint)>
- **How to apply:** <when it applies and what to do>
```

---

### R-001: Nothing merges without the owner's explicit go
- **Set:** kit default, confirmed 2026-12-13, owner: "keep the default rules"
- **Why:** the owner reviews and checks the work before code lands on `main`.
- **How to apply:** prepare the PR fully and wait for CI. Then give the owner the exact merge command (it works from any folder because it names the repo with `-R`). Either they run it, or you merge after they say "merge" for *that* PR. Approval for one PR doesn't carry over to the next.

### R-002: Real data and production are off-limits without asking
- **Set:** kit default, confirmed 2026-12-13, owner: "keep the default rules"
- **Why:** losing real data, or breaking something people use, is far worse than any bug.
- **How to apply:** tests and scripts run against local or test data only. Ask before touching production, real user or client data, or anything outside the repo.

### R-003: Free tiers unless the owner approves spending
- **Set:** kit default, confirmed 2026-12-13, owner: "keep the default rules"
- **Why:** paid plans, CI minutes and signing certificates cost money.
- **How to apply:** before suggesting anything that costs money (a paid plan, CI minutes beyond the free quota, hosting, a paid API), say what it costs and what the free alternative gives up.

### R-004: Clarence must not be interrupted; its owner should barely notice
- **Set:** 2026-12-13, owner: "get the project to a place that clarence corner can start migrations without interrupting the existing setup. I would like as little friction for them as possible since they are not a developer and would like the whole setup to need as little manual interference from them as possible."
- **Why:** Clarence is live and used daily; its owner is not a developer.
- **How to apply:** nothing on Clarence changes until the base is ready and the owner of this project says go. Migration steps keep the old setup working until the new one is checked, and have a one-step rollback. Anything Clarence's owner has to do must be one button or one copy-paste command with a plain explanation. Prefer automation over instructions.

### R-005: Clarence is read-only for this project's sessions
- **Set:** 2026-12-13 (from the earlier media-imac handover rules, applies here)
- **Why:** Clarence belongs to its owner and their own assistant works there.
- **How to apply:** read over `ssh clarence` to learn how things work; never edit, commit or restart anything there without asking first.

### R-006: Every sudo command goes through the owner
- **Set:** 2026-12-16, owner: "All sudo commands need to go through me, ALWAYS" (asked whether to set up passwordless sudo on brook)
- **Why:** the owner keeps control of admin actions on their machines.
- **How to apply:** never set up passwordless sudo or ask for the password. Copy scripts over as the normal user, then give the owner the exact `ssh -t <host> sudo …` command to run in their own terminal, with what success looks like. Read-only checks without sudo are fine to run directly.
