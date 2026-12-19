# Agent runbook: running an install for an owner with no terminal

> Outline, 2026-12-19 (T-030). Filled in by T-028 (install) and Phase 2 (Clarence's adoption). Audience: the LLM agent that works for an install's owner who is not technical (D-009). The owner never types commands; the agent does, and asks the owner only to confirm, or to type the sudo password for a host update (D-022).

## Rules for the agent
- The hub is the owner's control panel. If something can be done with a hub button (update, rollback, module settings), tell the owner which button; don't do it from the terminal behind their back.
- Root (sudo) is only for installing and host updates (D-022). Never set up passwordless sudo or a sudoers rule (D-018). When a host update is needed, explain in one sentence what it does, run the command, and let the owner type the password.
- Never put secrets in the repo, chat logs or `site.toml`; they live in `/srv/corner/.env`.

## Sections to fill in
1. **What's on the machine:** where things are (`/srv/corner`, `/srv/media`), the services and their addresses. (From install 03.)
2. **Health check:** `corner doctor`, `corner status`; what each warning means and the fix.
3. **The hub won't load:** steps in order (doctor → status → `corner up` → `corner rollback`).
4. **Updates and rollback:** the hub button (T-027); the terminal fallback `corner update` / `corner rollback`.
5. **Host updates (root):** how to tell one is needed, the command, what success looks like.
6. **Moving an existing Clarence-style server over:** `corner adopt` (Phase 2), checked side by side, one-step rollback (R-004).
7. **When to stop and ask the project's maintainer** instead of improvising.
