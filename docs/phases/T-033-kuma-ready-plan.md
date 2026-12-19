# Slice plan: T-033 Uptime Kuma ready without its setup screens

> Approved 2026-12-19, owner: "you can proceed with the build". See **As built** at the end. Owner: "for the kuma stuff either write a script that runs as part of the install or make it part of the install wizard, but I would like to avoid any highly technical setups."

- **Tracker item / phase:** T-033 · Phase 1 (core)
- **Decisions it depends on:** D-009 (no terminal for Clarence's owner, later), D-016 (setup wizard; this is its first automated step), D-018/D-022 (no root), ADR-0003 (`[[setup]]` steps). All Accepted.
- **Branch:** `feat/T-033-kuma-ready`

## What Kuma asks for today (checked on brook, Uptime Kuma 2.5.13)
1. A **database screen** (SQLite or MariaDB). On brook it's still waiting there: `/app/data` has no database yet.
2. An **admin account screen** (username, password).
Kuma has no setting to skip the second one; its setup happens over its live connection (socket.io). Its container already ships the client library its own password-reset tool uses, so the hub's installer can do the same from inside the container, with nothing extra installed.

## Behaviour
- **Before:** after `corner up`, opening Kuma shows the database screen, then the account screen.
- **After:** `corner up` sets Kuma up by itself, the first time only:
  - The database is SQLite, chosen through Kuma's own setting (`UPTIME_KUMA_DB_TYPE=sqlite`), so that screen never shows.
  - An admin account `admin` with a long random password is created. The password is kept in the install's secrets file (`/srv/corner/.env`, owner-only, never in the repo).
  - `corner up` prints the login once when it makes it ("Uptime Kuma: user admin, password …; `corner logins` shows it again"). `corner logins` prints it again any time.
  - If someone already made a Kuma account by hand, nothing changes and corner says so.
- Later: the hub's setup wizard (T-010) shows the same login on screen, and the media modules add their Kuma monitors with it, so nobody types monitors in.

## Changes
| Area | Files or components | What changes |
|---|---|---|
| core compose | `core/compose.yml` | `UPTIME_KUMA_DB_TYPE: sqlite` for Kuma |
| setup runner | new `cli/corner/setup.py`, `cli/corner/up.py` | Runs the enabled modules' `[[setup]]` steps after the services are healthy, in order, as the user; each step must be safe to run again. First real use of ADR-0003's setup steps (`corner apply` later reuses it). |
| core step | `core/module.toml` (`[[setup]] id = "kuma-admin"`), new `core/setup/kuma_admin.js` | Run inside the Kuma container (`docker compose exec`, its own Node and socket.io client): asks Kuma whether it needs setup, and if so sends the admin account. Password goes in by environment variable, never on a command line. |
| secrets | `cli/corner/render.py` or `setup.py` | Makes the password once (`secrets.token_urlsafe`), adds `CORNER_CORE__KUMA_PASSWORD` to `.env` (stays 600). |
| CLI | `cli/corner/cli.py` | `corner logins`: the logins corner made (Kuma for now). |
| tests | `cli/tests/`, `scripts/ci-core-up.sh` | Unit: step order, re-run safety, `.env` written once and owner-only. CI with real Kuma: after `corner up`, Kuma needs no setup and the saved password signs in; second `corner up` changes nothing; a hand-made account is left alone. |
| docs | `docs/install/03-core.md` §5, `cli/README.md` | Kuma line becomes "nothing to do; `corner logins` shows the login". |

## Checks
- **Data:** on brook Kuma has no database yet, so nothing is lost. An install where someone already set Kuma up by hand is detected and left as it is.
- **Security:** random password (not a default), kept only in the owner-only `.env`; printed only to the person running `corner up`/`corner logins`. Kuma still asks for a login on the network.
- **Effect on existing users:** brook only. Clarence untouched (R-005).

## Risks
- **Kuma changes its setup messages in a later version:** the step fails with a clear line and `corner up` still finishes (the services run; only the automatic login is missing). Kuma's version is pinned (D-013), and CI checks it on every change.

## Verification plan
- Unit tests as above; CI core job with real Kuma; on brook: `corner up`, then sign in to Kuma at `http://brook.local:3001` with what `corner logins` shows.

## Rollback
Revert the PR. A Kuma account made by it stays (delete Kuma's data folder `apps/uptime-kuma` to start over).

## Out of scope
Kuma monitors for each service (with the media modules), notifications (later), showing the login in the hub (T-010/T-023).

## As built (2026-12-19)
- **No generic `[[setup]]` runner yet.** Kuma's step is core-specific code in `cli/corner/kuma.py`, called by `corner up` when the `uptime-kuma` service is on. The generic runner comes with the first module that needs one (T-024), which can move this step onto it. Smaller change, same behaviour.
- **Accounts made by hand** (brook: the owner went through Kuma's screens on 2026-12-19, before this was built; owner asked "how would that be handled in the background?"): Kuma keeps only a hash, so corner can't read that password. `corner up` leaves the account alone and says once to run `corner logins set kuma`, which asks for the username and password, checks them with Kuma, and saves them in `.env`. Later the hub wizard asks the same on screen.
- Logins are saved single-quoted in `.env` (Compose reads them literally); a password with a `'` can't be saved (corner says to change it in Kuma). A login with 2FA can't be used.
- The login and password go to the container on stdin as JSON data, never on a command line.
- Checked against brook's real Kuma (read-only): the `check` action reached it and answered `needSetup: false` for the owner's hand-made account.
