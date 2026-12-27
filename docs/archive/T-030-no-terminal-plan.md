# Slice plan: T-030 no-terminal path for Clarence's owner

> Done 2026-12-19. Owner OK'd starting it ("you have my ok") and chose D-022 A ("go with your recommendation for root steps"). This plan holds one decision for the owner (D-022, below); the rest follows from accepted decisions. It must be settled before T-027 (updates) and T-028 (install), and before Phase 2.

- **Tracker item / phase:** T-030 · Phase 1 (settles design for T-027, T-028 and Phase 2)
- **Decisions it depends on:** D-009 (Clarence's owner: no terminal, their LLM agent may run things), D-013 (manual Update button), D-016 (setup wizard), D-018 (root steps shown as a command), D-021 (public image, Accepted 2026-12-19), R-004, R-006.
- **Branch:** `docs/T-030-no-terminal` (docs only; the code lands in T-027, T-028 and T-010)

## Behaviour
- **Before:** every flow assumes someone who can use ssh and sudo: install 01–04, `corner up`, `corner doctor`, Samba, and D-018's "here is the root command" for module steps. Fine for this project's owner, not for Clarence's.
- **After:** a written list of every flow Clarence's owner meets, each with its no-terminal path and the slice that builds it. Plus one decision, D-022, on how root steps work on an install whose owner has no terminal. T-027 and T-028 are planned against it.

## The audit
| Flow | Today | No-terminal path | Built in |
|---|---|---|---|
| Getting the software | GitHub token + `docker login` | Public image, no login (D-021) | PR #10 |
| First install (blank Debian) | install 01–04 over ssh | Debian installer from USB (physical, unavoidable), then **one** command from the public install bundle, then the hub's browser wizard. For Clarence this isn't needed: it's adopted, not reinstalled | T-028, T-010 |
| Moving Clarence over | — | `corner adopt` run by **their LLM agent** following a runbook in `docs/handover/`; the owner only confirms in the hub. Old setup keeps running until checked (R-004) | Phase 2 |
| Updates | `corner update` (planned) | Hub admin: "update available" → **Update** button → user-level host bridge (request file → systemd path unit running `corner update` as the user). Rollback button the same way | T-027 |
| Turning modules on/off, settings | edit `site.toml`, `corner up` | Hub wizard writes settings through the same user-level bridge | T-010 |
| Checking health | `corner doctor`, `corner status` | Hub admin page shows doctor's lines and service status | T-023/T-027 |
| **Root steps** (host units, mounts, Samba, power-on) | D-018: command shown for the owner | **D-022 below** | T-027 |
| Something broke, hub won't load | ssh | Their LLM agent, with a runbook (`docs/handover/`): `corner doctor`, `corner rollback`. Uptime Kuma alerts point to it | T-028 |

Root steps are the only flow with no clear path yet: everything else is a hub button backed by a bridge that runs as the normal user (no root, so D-018 and R-006 are untouched).

## Decision needed: D-022 root steps on an install whose owner has no terminal
**Why now:** T-027's bridge design depends on it, and Clarence already has root-level pieces (power-on after outage, PS3/TV extras) that its modules will bring.

**Options:**
- **A. Do root work only at install, never at runtime.** Host setup installs every root piece any module could need (units off by default); modules may only *switch on* units a user-level service can control, never install new ones. Updates that need new root pieces ship as a separate "host update" the LLM agent runs once with the owner typing the sudo password. → results in: no root helper running ever; rare (maybe yearly) agent-led steps for Clarence. Cost to reverse: low. Affects: module contract (`root = true` steps only in host setup), T-027.
- **B. A root host helper with a fixed list of actions.** A root-owned systemd path unit that runs only named actions shipped in the release (no arguments from the hub, no shell), each reviewed code; the hub shows a confirm button. Chosen per install: `[core] root_steps = "button"` for Clarence, `"command"` for brook (your R-006 stays as it is). → results in: every flow is a button for Clarence; a root-level component exists on that install, so a bug in it is a root bug. Cost to reverse: medium. Affects: D-018 (amended for "button" installs), T-027, security review.
- **C. Keep D-018 everywhere; their LLM agent runs the shown command** and Clarence's owner types the sudo password when asked. → results in: nothing new to build; the owner still sees a password prompt for every root step. Cost to reverse: low. Fails D-009's "no terminal" for these steps.

**Recommendation: A.** It keeps the safest property (nothing root runs from the hub, ever) and matches how rarely root steps happen: on Clarence, root changes were the power-on service, the screen blank and Samba, all one-time host setup. If root steps turn out to be frequent, move to B then (revisit trigger).
**If deferred:** T-027 builds only the user-level bridge (needed in every option); module root steps stay D-018 commands; Phase 2 can't start.

## Changes (this slice: docs only)
| Area | Files | What changes |
|---|---|---|
| decisions | `docs/decision-register.md` | D-022 recorded; D-018 amended per the choice |
| plans | `docs/phases/01-core-media-plan.md` (T-027, T-028 rows), `docs/adrs/0003-…md` (root steps) | The bridge is user-level; root steps per D-022 |
| handover | `docs/handover/` | Outline of the agent runbook for Clarence's owner's assistant (filled in by T-028) |
| tracker | `docs/tracker.md` | T-030 → done; new rows if D-022 needs work beyond T-027 |

## Checks
- **Security:** every option keeps "no passwordless sudo, no sudoers" (D-018, R-006). B adds a root component, which is why it's not recommended.
- **Effect on existing users:** none now; brook's flow is unchanged.

## Out of scope
Building the bridge, wizard or install bundle (T-027, T-010, T-028). Clarence itself (R-005).
