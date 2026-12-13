# Roadmap

Phases run in order. A phase ends when its **exit gate** is met and the owner accepts it. Record the evidence with `templates/phase-gate.md` in `phases/`. The assistant doesn't start the next phase's work until the gate is accepted. If the owner wants to skip ahead, record that as a decision.

The phases below are a sensible default. Adjust them at bootstrap.

## Phase 0: Setup and feasibility
**Goal:** prove the toolchain works and the riskiest part is possible, before investing in features.
- Toolchain verified, `context/environment.md` filled in
- A "hello world" that builds, tests and (if it deploys) deploys
- Spike: the one or two riskiest technical unknowns, proven in a throwaway branch
- D-001 to D-005 accepted

**Exit gate:** the skeleton builds, tests and runs where it's meant to; the risky unknowns are shown to work (or an alternative is chosen); the decisions are recorded.

## Phase 1: Minimum useful version
**Goal:** the smallest version that does the core job for its first user.
- Core capability (from `product-scope.md` items 1–N)
- Automated tests for the core; manual checklist passed

**Exit gate:** the first user uses it for real and confirms it does the job; tests are green.

## Phase 2: Hardening
**Goal:** safe for other people to use.
- Error handling, edge cases, security basics (secrets, input validation, auth if any)
- Backups and restore tested, if it stores data
- Monitoring or at least a health check, if it runs somewhere

**Exit gate:** a real user (or the owner across real use) reports no blocking issues for an agreed period.

## Phase 3: Release and handover
**Goal:** others can install, run, update or take it over.
- Versioned releases, changelog
- Handover docs in `handover/` complete and the clean-room check passed (D-009)
- Support and update process documented

**Exit gate:** the first release is out, and someone who didn't build it can run it from the docs alone.
