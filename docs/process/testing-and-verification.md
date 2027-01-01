# Testing and verification

What the assistant can verify alone, what needs the owner, and how results are reported, so "it works" always means the same thing. Strategy accepted 2026-12-17 (D-005, option A): **"verified" in a PR means layers 1 and 2 green in CI**; installs are layer 4, run by the owner from a checklist.

## This project's commands (repo root)

| Layer | Command | Needs | CI job |
|---|---|---|---|
| 1 | `npm ci && npm -w hub run build && npm -w hub run typecheck` | Node 22 | Hub |
| 1 | `bash scripts/ci-render-examples.sh` | Python 3.11+, Docker Compose (CI or brook) | corner CLI |
| 1 | `bash scripts/ci-hub-smoke.sh` | a finished hub build | Hub |
| 1 | `bash scripts/ci-plugin-install.sh` | Docker Compose >= 2.20 (CI or brook, from a /tmp copy) | corner CLI |
| 1 | `bash scripts/ci-plugin-proxy.sh` | a finished hub build; Docker, or `PLUGIN_RUNNER=python` on the laptop | Hub |
| 1 | `bash scripts/ci-image-check.sh` | Docker or Podman (`--format docker`) | Hub image |
| 1 | `shellcheck scripts/*.sh hardware/**/*.sh`, `bash scripts/check-context.sh` | shellcheck | Shell scripts, Context |
| 2 | `npm -w hub test` (Vitest) | Node 22 | Hub |
| 2 | `python3 -m unittest discover -s cli/tests -t cli` | Python 3.11+ | corner CLI |
| 4 | Checklist in the PR, run on brook (then Clarence per module, with its owner) | the owner | none |

Not covered yet: a real browser (plugin frame sandbox, resize, clicks). Add browser tests when Phase 1 has real hub pages (D-005 revisit trigger).

## Layers

| Layer | What | Who runs it | When |
|---|---|---|---|
| 1. Static | Build, typecheck, lint, formatting | AI (+ CI) | Every commit |
| 2. Unit | Tests for the core logic, no network or database | AI (+ CI) | Every commit |
| 3. Integration / end-to-end | Tests against a real database, a local server, a browser, a test account | AI, if the environment is available; otherwise say so | Every PR that touches behaviour |
| 4. Manual | Checklist in the PR (from `docs/templates/manual-test.md`): real devices, visual results, third-party flows, judgement calls | Owner | Every PR with user-visible change; every release |

Write down, per layer, the exact command and what the assistant needs to run it (a Docker service, a test account, a `.env` the owner provides). Anything the assistant can't run on its own machine is layer 3 or 4: say so in the PR instead of skipping it quietly.

## Proof levels

How far a task has really got. Each level includes the ones before it. The task's note says which one it needs and which it has reached; `scripts/archive.sh` compares them.

| In the note | Means |
|---|---|
| `built` | It exists and builds |
| `tested` | Its own tests pass (layers 1 and 2) |
| `integrated` | It works with the parts around it (layer 3) |
| `real use` | It works where it's really used: the real device, data or service |
| `accepted` | The owner has checked it and said yes |

Use the lowest level that would catch a real failure. Admin and docs tasks need none.

## Test data

- Tests use fixtures and throwaway databases, never real user or client data (R-002).
- Keep fixtures small and describe each one: what's in it and which tests use it.

## Reporting results (in the PR and the task's note)

```
Verification
- Static: build + typecheck + lint ✅ (0 warnings)
- Unit: 31/31 passed (output in the CI log)
- Integration: 4/4 passed against a local Postgres 17 in Docker, run 2026-11-20 14:05 SAST
- Manual: ⏳ owner to run the checklist below
- Not covered: Safari on iOS (no device here), the email provider's live sandbox
```

Rules:
- Quote real output. Never paraphrase a failure as a pass.
- Say what *wasn't* covered and why.
- "Works" requires the relevant layer to have actually run, with versions noted.
- When the owner reports a manual check result, record it in the PR (a comment) and the task's note, in their words.

## When something fails that the assistant can't reproduce

Ask the owner for:
1. Where it happened: device, OS, browser or app version, environment (local, preview, production).
2. The exact steps, from the start.
3. A screenshot of any error, and any log or request ID.

Write the reproduction steps into the tracker item before fixing. Add a gotcha if the cause was surprising.
