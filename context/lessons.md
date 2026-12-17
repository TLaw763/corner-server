# Project lessons: how to work on corner-server

Lessons observed while working on this project, each backed by evidence: the owner corrected the assistant, or an approach failed and another worked. If the project-kit improver is on, it updates this file after sessions (in the working tree, not committed); the wrap-up commits it. If it's off, the assistant adds a lesson here at wrap-up when the owner corrected how it worked.

This file is not the place for rules the owner set (`working-rules.md`), traps with a symptom and a fix (`gotchas.md`) or progress (the handoff). When the owner confirms a lesson as a rule, move it to `working-rules.md`.

Format: `- <imperative lesson>. (evidence: <few words>; seen N×; last YYYY-MM-DD)`
- Notes/handoff commits pushed straight to main while a PR is open can conflict in `docs/tracker.md` (same rows edited on both sides). Before giving merge commands, check each open PR with `gh pr view N --json mergeable` and `git merge-tree` between PR branches; if it conflicts, merge main into the PR branch and keep the newer text per row. (evidence: user's `gh pr merge 5` failed with merge conflicts on tracker.md; fixed by merging main in; seen 1×; last 2026-12-17)
- `gh` here lacks permission to read GitHub packages, so the visibility of the `corner-hub` image can't be checked from the CLI. Ask the user to check the Packages tab instead. (evidence: package versions API call refused; seen 1×; last 2026-12-17)
- Before writing install or setup steps, check who will run them: Clarence's owner is not technical and must never need a terminal or dev tools from Phase 2. Don't treat developer-only steps (tokens, ssh, sudo) as the intended path without saying so. (evidence: owner questioned the GHCR token step in install 03; seen 1×; last 2026-12-17)
- Check how reversible a GitHub setting really is before quoting a cost to reverse: a public GitHub package can't be made private again. (evidence: told owner "low", had to correct; seen 1×; last 2026-12-17)
