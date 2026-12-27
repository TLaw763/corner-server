# Slice plan: T-022 hub login with Jellyfin, sessions, database

> Approved 2026-12-19, owner: "build the login". Phase 1 slice 3 ([Phase 1 plan](../phases/01-core-media-plan.md)). See **As built** at the end for what differs.

- **Tracker item / phase:** T-022 · Phase 1
- **Decisions it depends on:** D-001 (Next.js + `node:sqlite`), D-003 (data in `/srv/corner`), D-010 (keep Clarence's API paths and DB tables), T-017 (the hub sees only its own folder). All Accepted.
- **Branch:** `feat/T-022-hub-login`
- **Reference (read-only, not copied):** Clarence's `hub/src/lib/auth.ts`, `lib/db.ts`, `app/api/auth/*`, `app/login` (media-imac `ede9bfc`).

## Behaviour
- **Before:** anyone on the network who opens `http://brook.local` sees the hub and every plugin panel. The hub has no database and can't write anything.
- **After:**
  - Opening the hub without being signed in shows a **sign-in page**: Jellyfin username and password. The same accounts as Jellyfin, so there are no new passwords to manage. Jellyfin admins are hub admins.
  - If Jellyfin's own setup wizard isn't done yet, the sign-in page says so and links to it, instead of failing.
  - After sign-in the hub looks as it does now, plus the user's name and a **Sign out** button.
  - Sessions last 90 days (as on Clarence: home network, TVs and phones shouldn't keep asking). Signing out ends the session on the server too.
  - Plugin panels and plugin APIs (`/m/…`, `/api/m/…`) need a session. The hub tells the plugin who is signed in with `X-Corner-User`, `X-Corner-User-Name` and `X-Corner-Admin` headers, and strips any copies of these headers sent by the browser.
  - `/api/health` and `/api/theme.css` stay open (Docker's healthcheck and plugin frames need them).
  - Wrong passwords: after 5 failures for one username or address within 10 minutes, the hub waits 30 seconds before it tries Jellyfin again for them.

## Changes
| Area | Files or components | What changes |
|---|---|---|
| hub state | `core/compose.yml` | New writable mount `${CORNER_DATA}/apps/hub:/state` for the hub, which runs as the install's user (`user: ${CORNER_UID}:${CORNER_GID}`). It still can't see `.env` or the rest of `/srv/corner` (T-017); `/data` stays read-only. `JELLYFIN_URL=http://jellyfin:8096` (compose network). `corner up` makes the folder. |
| database | new `hub/src/core/db.ts`, `hub/src/core/migrations/` | One SQLite file `/state/hub.db` (`node:sqlite`, WAL). Numbered migrations per module (`core/001-sessions.sql`, …) with a `schema_migrations (module, version, applied_at)` table, run in order at start; a failed migration stops the hub with a clear log line. `001-sessions` is Clarence's `sessions` table, column for column, so Clarence's database can be adopted later (D-010). |
| session secret | `hub/src/core/auth.ts` | Tokens are random (32 bytes); the database keeps only a keyed hash. The key is made on first start and kept in `/state/session.key` (owner-only), so no secret goes into `.env` or `hub.json`. |
| auth | new `hub/src/core/auth.ts`, `hub/src/core/jellyfin.ts` | Sign-in against Jellyfin's `/Users/AuthenticateByName`; admin from the user's policy; cookie `corner_session` (httpOnly, SameSite=Lax; not `Secure` while the LAN is plain HTTP, as on Clarence); the failure limit above (kept in memory). |
| routes | `hub/src/app/login/page.tsx`, `app/api/auth/{login,logout,me}/route.ts` | Same API paths as Clarence (D-010). |
| gate | `hub/src/app/page.tsx`, `app/m/…`, `app/api/m/…`, `hub/src/core/proxy.ts` | A `requireSession()` check in each page and route (not a global middleware, so `node:sqlite` stays on the Node runtime and each route says what it needs). Proxy forwards the user headers. |
| plugin guide | `docs/modules/` plugin guide | The user headers, and that plugins must trust them only from the hub (they aren't reachable from outside: plugins publish no ports). |
| CLI | `cli/corner/up.py` | Makes `apps/hub` with the user's ownership before start. |
| tests | `hub/src/core/*.test.ts`, `scripts/ci-core-up.sh` | See verification. |
| docs | `docs/install/03-core.md` §5, `docs/architecture.md` | "Sign in with your Jellyfin admin" after Jellyfin's wizard. |

## Checks
- **Data:** new database file in `apps/hub/` (backed up with the other app folders, T-027). Nothing else changes. Clarence's later adoption: the `sessions` table matches; Clarence's other tables arrive with their modules' migrations.
- **Security:** passwords go only to Jellyfin, never stored or logged. Session tokens hashed with a key. Header spoofing blocked by stripping. Failure limit against guessing. No session needed for health and theme only. Cookie not `Secure` until HTTPS (Tailscale, later), same as Clarence: noted as a known limit.
- **Platforms:** hub image (`linux/amd64`), brook. No new npm packages (`node:sqlite` and `node:crypto` are built in).
- **Effect on existing users:** brook isn't running the hub yet, so no one is signed out. On Clarence's switch-over (Phase 2) people sign in once more, because the cookie name differs.

## Risks
- **Hub image needs the user's UID** (`user:`): the image's files are root-owned and read-only already, so running as UID 1000 instead of `node` changes nothing for the code. Checked by the CI image check.
- **Jellyfin down = nobody can sign in.** Existing sessions keep working (they're checked in the hub's own database). The sign-in page says Jellyfin can't be reached.
- **Migrations go wrong on a real database:** the hub refuses to start rather than run half-migrated; each migration runs in a transaction; T-027 adds backups before updates.

## Verification plan
- **Unit (Vitest):** migrations (order, already applied, failure rolls back, Clarence's existing `sessions` table accepted), session create/read/expire/delete, key file created once with mode 600, failure limit, header stripping, `requireSession` on each gated route.
- **Integration (CI, real containers):** `ci-core-up.sh` completes Jellyfin's startup wizard through its API with a throwaway user, then: hub without a cookie → sign-in page; wrong password → 401; right password → cookie, home page shows the name; plugin route without a cookie → 401, with a cookie → the plugin sees the user headers and not a spoofed one; sign out → cookie no longer works; hub restart → session still valid.
- **Manual checklist (owner, brook):** after Jellyfin's wizard, open `http://brook.local`, sign in with the Jellyfin admin, see your name, sign out, sign in on a phone too.

## Rollback
Revert the PR and release. The `apps/hub` folder can stay or be deleted; nothing else reads it.

## Out of scope
Seerr user matching (T-025, the column stays empty until then). Hub look and the admin page (T-023). HTTPS (later, with Tailscale). Users made in the hub (Jellyfin stays the place for accounts).

## As built (2026-12-19)
- **Plugins aren't gated by a session.** The plan said plugin pages and APIs need one. They can't yet: a plugin's panel is a sandboxed frame (opaque origin), so its own requests (fetch, images, scripts, links) don't carry the hub's cookie, and the cookie can't be `SameSite=None` without HTTPS. Requiring a session would break every plugin panel. Built instead: the user headers are added when the cookie came along and always stripped from clients; the plugin guide says plugins must not rely on them. Gating plugins properly (a per-frame token) is **T-031**. Hub pages and built-in module APIs do need a session.
- **Failure limit per username only, 2 tries.** The hub has no proxy in front, so it can't see a client's real address (`X-Forwarded-For` is whatever the client sends). After 2 tries for one username within 10 minutes, each next one waits 30 s. Tries are counted before Jellyfin answers, so a burst can't get past. No limit across all usernames: it would let anyone on the network lock the whole household out (review finding). 2 stays below Jellyfin's own lockout (3 wrong passwords for users, 5 for admins, by default), which a Jellyfin admin undoes in Dashboard → Users.
- **Admin and existence are remembered from sign-in** (as on Clarence). Deleting a user or removing admin in Jellyfin doesn't sign them out of the hub; documented in install 03, and **T-032** re-checks against Jellyfin once the hub has a Jellyfin API key (the media modules set one up, T-024).
- **Plugin user headers are a hint, not proof:** another container on the install's network can send them to a plugin directly. Plugin guide says so; T-031 adds a check plugins can verify.
- Review fixes (2026-12-19, `/code-review medium`, 8 findings): open redirect after sign-in (tab/newline tricks), burst past the limit, household lockout through the global limit, limit above Jellyfin's lockout, stale admin (documented, T-032), cross-site sign-out, plugin header trust wording, setup notice shown before sign-in. All fixed or documented.
- Migrations run once at start from `hub/src/instrumentation-node.ts`; a failure stops the hub with one line (`hub can't start: its database …`).
- No CLI change was needed: `corner up` already makes missing mount folders under the install's folders, so `apps/hub` is made as the user.
- The hub ends the Jellyfin session its sign-in creates (`/Sessions/Logout`), so Jellyfin doesn't collect one "device" per sign-in.
