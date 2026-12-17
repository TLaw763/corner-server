# Phase 0 gate record

- **Phase:** 0: Foundations and spikes
- **Date:** 2026-12-17
- **Accepted by:** owner: "inventory OK" (the last open criterion, 2026-12-17), after D-005 ("We can proceed with your recomendation.") and PR #7 ("Merge done") the same day
- **Decision:** accepted with carry-overs (below)

## Exit criteria (from roadmap.md)
| Criterion | Evidence (PR, test output, checklist) | Met? |
|---|---|---|
| A sample site with two modules renders a valid compose file | `sites/examples/two-modules`; `scripts/ci-render-examples.sh` renders it and checks Docker Compose's own `config` view (right services, disabled module left out, values kept literally), CI on every PR since PR #2 (`50f2fec`) | yes |
| … and a hub that shows only those modules | `scripts/ci-hub-smoke.sh` (17 checks): two-modules shows example-web only, a module turned off is hidden and its API 404s, a broken panel doesn't take the page down; PR #4 (`db2f76a`), green on every PR since | yes |
| A test tag produces a pullable image | Tag `v0.1.0-rc.1` on `0a7cbb5`, Release run 50102519044 green: `ghcr.io/tlaw763/corner-hub:0.1.0-rc.1` pushed, pulled back by digest and ran `scripts/ci-image-check.sh`; PR #5 (`513f134`) | yes |
| Inventory reviewed by the owner | `docs/inventory.md` (T-002, from media-imac `ede9bfc`); owner: "inventory OK" (2026-12-17) | yes |

Beyond the gate, also done in Phase 0: plugins installable at runtime and shown by the hub (T-015, D-019: PR #6 `0a7cbb5`, PR #7 `4650c50`); brook installed with host setup and screen blank (PR #1 `331a751`, PR #3 `323accb`).

## Verification
- Environments and platforms tested: CI (ubuntu-latest, Node 22, Python 3.11, Docker Compose 5.1.x); the Fedora laptop (Node 22.23.4, Python 3.15.2, Podman 6.2.1 for the image); brook (Debian 13, Python 3.13.5, Compose 5.8.1, read-only checks from /tmp copies only).
- Automated test results (main at `4650c50`): Vitest 86/86, Python `unittest` 78/78, hub smoke 17/17, plugin proxy 36/36, plugin install (example + 13 unsafe variants refused), image check 6/6. All CI jobs green on PR #7 (run 50106290746).
- Manual checks run: brook host setup (PR #1) and screen blank (PR #3, backlight goes dark, confirmed 2026-12-17). Plugin checklist (PR #7) waits for the hub on brook (Phase 1).

## Decisions
- Accepted in this phase: D-001 to D-008, D-010, D-011, D-013 to D-019; ADR-0001, ADR-0003. D-005 testing strategy accepted 2026-12-17 (option A).
- Still open, and why that's OK for Phase 1: D-009 handover audience (deferred to before Phase 3); D-012 how Clarence's changes reach the repo (deferred to Phase 2; Clarence isn't touched in Phase 1, R-004/R-005).

## Conditions or carry-overs
- `corner-hub` package visibility on GitHub not checked (gh token lacks `read:packages`): owner checks the Packages tab shows **Private**. Before Phase 1's first install pulls the image.
- T-012 Wi-Fi → NetworkManager on brook: blocked until the owner has a network cable.
- No browser tests (D-005 revisit trigger: once Phase 1 has real hub pages).
- GitHub Actions still on Node 20 versions (`actions/checkout@v4`, `setup-python@v5`): small follow-up PR.

## Next phase
Phase 1: core + media on brook. First items: a Phase 1 slice plan for the owner's OK (hub service in compose with T-017, core services, first media modules from the inventory), then the follow-up PR for the Actions versions.
