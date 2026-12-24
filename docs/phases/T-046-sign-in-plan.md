# Slice plan: T-046 sign-in on all download apps

**Status:** waiting for the owner's OK (written 2026-12-24). No code yet.

- **Tracker item / phase:** T-046 · Phase 1
- **Decisions it depends on:** D-034 (one password per app, or one for all): **open**, below
- **Branch:** `fix/T-046-app-sign-in`

## Behaviour
- **Before:** anyone on the home network, guests and smart devices included, can open Sonarr, Radarr, Prowlarr and qBittorrent without signing in. There they can delete shows and files, start any download, and read the apps' keys. Only Seerr asks for a login.
- **After:** all four ask for a login, wherever the visitor is. corner makes the login and `corner logins` shows it. Requests, searching, downloading and the hub work as before, and nobody who only uses the hub notices anything.

## Why this doesn't break the apps
Checked in the code on 2026-12-24:

| Who calls | How it signs in today | Affected |
|---|---|---|
| Hub, Seerr and Prowlarr → Sonarr, Radarr | API key | no |
| corner's setup steps → Sonarr, Radarr, Prowlarr, Seerr | API key | no |
| Sonarr, Radarr, corner's steps → qBittorrent | user `admin` and corner's password | no |
| Docker health checks | `/ping`, and qBittorrent's sign-in page: open without a login | no |
| The hub's links to Sonarr's and Radarr's queue (admins only) | the visitor's browser | yes: the app's login page comes first |

## Changes
| Area | Files or components | What changes |
|---|---|---|
| Sonarr, Radarr, Prowlarr | `modules/{series,movies,downloads}/compose.yml` | `…__AUTH__REQUIRED: Enabled` |
| their login | the three `module.toml` files | a secret `web_password`, made by corner like the API keys |
| | `cli/corner/setupkit.py`, the `sonarr`, `radarr` and `prowlarr` steps | one shared helper: try corner's login; if it's refused, set it through the app's API (`/config/host`) and try again |
| qBittorrent | `modules/downloads/setup/downloadkit.py` | `bypass_auth_subnet_whitelist_enabled` off; it already has a password |
| `corner logins` | `cli/corner/cli.py` | lists `sonarr`, `radarr`, `prowlarr`, `qbittorrent`; `show` prints one password; `--check` tries them |
| tests | `cli/tests/`, `scripts/ci-check-downloads.py`, `scripts/ci-backup-drill.py` | see the verification plan |
| docs | the three modules' READMEs, install 05, 06 and 08 | "no sign-in from home" becomes how to sign in |

**Assumptions, unless the owner says otherwise**
- The user name is `admin`, as in qBittorrent.
- A login the owner made by hand in an app, under another name, is left alone. corner puts back only its own `admin`.
- Passwords are shown in the terminal only. Clarence's owner must not need one, so before Clarence moves over the hub or the wizard has to show them (T-030's area).

## Checks
- **Data:** none migrated. The next `corner up` makes the passwords and sets the logins.
- **Security:** passwords live in the install's `.env` only, and are never printed except by `corner logins show`. Between an app's start and its setup step nobody can sign in, so it fails closed.
- **Restore onto a new disk:** corner makes new passwords there, and the restored app still has the old one. The same "refused, so set it again" path covers it.
- **Effect on existing users:** the owner signs in once per app and browser.

## Risks
- **An app update changes the login API.** `corner up` then says which app's step failed; the API key keeps working, so the hub and downloads carry on.
- **The source read for this plan was the apps' current code, not our pinned versions.** CI proves it on the pinned ones before the PR is ready.
- **qBittorrent bans an address for an hour after five wrong passwords.** Someone mistyping bans only their own device. corner itself comes in through Docker's address, which some home-network connections share (IPv6, for example), so they could lock corner out as well; the `qbittorrent` step says so when it happens.

## Verification plan
- **Unit:** the helper (login works: nothing changes; refused: set once, tried again; still refused: a clear error; another user name: left alone); passwords never appear in a listing.
- **CI (real apps):** each app without a login gets the login page or a refusal, and lets corner's login in. A second `corner up` changes nothing. A request still reaches Sonarr, and Sonarr and Radarr still reach qBittorrent. The backup drill checks every login after a restore onto a new disk. From CI's address qBittorrent asked for a login before this change too, so there the setting itself is checked.
- **Owner on brook:** open the four apps from a phone on the wifi: each asks for a login, and the one from `corner logins show` works. Request something in the hub and see it download.

## Rollback
Revert the PR and run `corner up`: the apps go back to no sign-in from home. The saved logins do no harm.

## Out of scope
- Homepage, which has no login of its own and shows only links. Uptime Kuma and Jellyfin already have one.
- Signing in to the apps with a Jellyfin or hub account.
- HTTPS.

## Decision needed: D-034, one password per app or one for all four
**Why now:** it decides where the passwords are kept, and so how the steps read them.

- **A. One per app (recommended).** Four passwords, shown by `corner logins show sonarr` and so on. A leaked one opens one app. It uses what corner already has: each module keeps its own secrets. Cost to reverse: low.
- **B. One for all four.** One password to remember. A leak opens all four, and corner needs a new way to share a secret between modules, which it refuses today on purpose. Cost to reverse: low to medium.

**Recommendation: A.** The browser remembers them, and everyday use goes through the hub, which needs none of them.
**If deferred:** T-046 waits, and the apps stay open to the home network.
