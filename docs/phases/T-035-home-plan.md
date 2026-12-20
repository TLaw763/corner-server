# Slice plan: T-035 Home dock item and home view (Phase 1)

> Approved 2026-12-20, owner: "approve the plan with downloads and requests on Home" (D-031 A). Clarence's home (`media-imac/docs/09-hub.md` §6 and §10) is a feature reference only; the code is written fresh.

- **Tracker item / phase:** T-035 · Phase 1
- **Decisions it depends on:** D-019 (built-in hub parts), D-023 (Clarence's dock and top bar), D-024 (the hub's Jellyfin key), D-025/D-030 (requests through Seerr). All Accepted. D-031 (what Home shows): A.
- **Branch:** `feat/T-035-home-view`

## Behaviour
- **Before:** the hub opens on the first module in the dock (Series on brook). There is no Home item; to see what you were watching you open Jellyfin.
- **After:**
  - The dock gets a **Home** item, in the middle as on Clarence (D-023). The hub opens on Home.
  - Home shows, for the signed-in person (their own Jellyfin user, so each household member sees their own):
    1. **Continue watching:** things started but not finished, with how far in.
    2. **Next up:** the next episode of shows they're following.
    3. **Recently added:** newest films and episodes in the library.
  - With `downloads` on, Home also shows a small **Downloading now** strip and **Your requests** (D-031, recommended A).
  - Each card opens the hub's details page; "Play" opens the item in Jellyfin (there's no player in the hub yet).
  - A section with nothing in it is left out. A new install with an empty library shows one plain line: what will appear here, and that requests start in Series or Movies.

## Changes
| Area | Files or components | What changes |
|---|---|---|
| hub core | `hub/src/core/home.ts` (new) | Calls Jellyfin with the hub's key as the person (`userId`): resume list, next up, latest items. Maps them to cards (poster through `/api/img/jellyfin`, progress %, "S2 · E5"). Each call bounded (12 items) and with its own timeout, so one slow call doesn't block the others. Jellyfin 10.11's endpoints checked against a real 10.11.11 container before use (training data may be stale). |
| hub deck | `hub/src/core/deck.ts`, `hub/src/app/dock.tsx`, `hub/src/app/page.tsx` | Home is a built-in dock item (the core's, not a module). It sits in the middle of the dock and is picked when `?m=` names nothing. Modules keep their order (`site.dock`). |
| module contract | `hub/src/core/module.ts` | `HubModule.home?: Panel[]`: a module can add sections to Home. `downloads` uses it for "Downloading now" and "Your requests"; later modules (anime, games) can add theirs without touching the core. |
| downloads | `modules/downloads/hub/index.tsx`, `hub/src/core/requests.ts` | The two Home sections; "Your requests" lists the person's own Seerr requests and their status (waiting, approved, downloading, available). |
| views | `hub/src/app/media.tsx`, `globals.css` | A horizontal card row for Home sections, with progress bars; reuses the theme tokens (D-023), at desktop and phone width. |
| tests | `hub/src/core/home.test.ts`, `deck.test.ts`, `requests.test.ts`; `scripts/fake-jellyfin.py`; `scripts/ci-*.sh` | Mapping and ordering units; Home in the middle; empty sections dropped. The fake Jellyfin gets resume/next-up/latest. Smoke checks: Home is the landing view and renders each section. Per the lessons, grep every `scripts/ci-*.sh` for checks of the old landing page. |
| docs | `docs/architecture.md`, `docs/handover/`, module contract doc | Home, the `home` sections in the module contract, and what Jellyfin calls the hub makes. |

## Checks
- **Data or schema changes:** none. Nothing is stored; Home reads Jellyfin and Seerr on each visit.
- **Security:** every call is made for the signed-in person's Jellyfin id from the session, never one from the URL. Jellyfin applies their access rights. "Your requests" shows only their own requests (Seerr user matched as in T-025 C, no fallback to another user). Keys stay in the hub's env.
- **Platforms:** the hub only; a new hub image (rc.8). No change to `corner` or the modules' compose.
- **Effect on existing users:** the hub opens on Home instead of Series. Nothing else moves.

## Risks
- **Jellyfin's endpoints moved between versions** (the resume and latest lists changed paths in 10.9+). Mitigation: checked against the pinned 10.11.11 in Podman and in CI's core job.
- **A slow brook:** three Jellyfin calls plus Seerr per visit. Mitigation: calls run together, are small (12 items each) and time out on their own; noticed as a slow Home on brook.
- **Layout drift from Clarence** (lesson from rc.4/rc.5): screenshots of Home at 1280 and 390 px, signed in, next to Clarence's home, before I ask you to look.

## Verification plan
- **Unit:** Vitest for the mapping (progress, episode labels, empty lists), dock order with Home in the middle, sections dropped when empty.
- **Integration / end-to-end:** smoke against the fake Jellyfin; locally a real Jellyfin 10.11.11 + Seerr in Podman with one played-halfway film and a show with a next episode; CI 5/5.
- **Manual checklist (owner, on brook after rc.8):**
  1. The hub opens on Home, and Home is in the middle of the dock.
  2. Start Your Name. in Jellyfin, stop halfway: it shows in Continue watching with its progress.
  3. Watch a Ted Lasso episode: the next one shows in Next up.
  4. Recently added shows what arrived; Downloading now and Your requests match the Downloads page.
  5. Desktop and phone width look right.

## Rollback
Revert the PR, or set `hub_tag` back to `0.1.0-rc.7` in `site.toml` and run `corner up`. Nothing is stored, so there's no data to undo.

## Out of scope
- **New for you** (new seasons of shows you watch, Clarence §11): needs caching and a Seerr call per show; its own item later.
- A player in the hub, "Play on TV", the parallax deck and big search box on Home.
- The indexer picker (T-036).

## Decision for the owner: D-031, what Home shows
- **A. (recommended)** Continue watching, Next up, Recently added, plus Downloading now and Your requests when `downloads` is on. → Home answers "what can I watch, and is my request coming?" in one place, as on Clarence. About a day; the requests data already exists from T-025 C.
- **B.** Only the three you named. → Smaller (most of a day); requests stay on Series/Movies/Downloads. Adding them later is easy.
- **C.** A plus New for you. → Closest to Clarence, but roughly doubles the slice (caching, a Seerr call per show).
