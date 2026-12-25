# Slice plan: T-046 sign-in for the download apps

**Status:** approved in a changed form by the owner on 2026-12-25: "build this as a feature that can be enabled and configured in the admin pannel but not a strict requirement" (D-034). The first version of this plan (always on, passwords made by corner) is in git history (`95c8009`).

- **Tracker item / phase:** T-046 · Phase 1
- **Decisions it depends on:** D-034 (Accepted)
- **Branch:** `feat/T-046-app-sign-in`

## Behaviour
- **Before:** anyone on the home network can open Sonarr, Radarr, Prowlarr and qBittorrent without signing in, and nothing in corner can change that.
- **After:** the same, until an admin opens the hub's admin page → **Sign-in for the download apps**. There they turn it on per app or for all at once, type the login, change it, or turn it off. It applies at once, without a restart. The hub, requests and downloads work the same either way.

## How it works
- **Each app holds its own setting and login.** The hub changes them through the apps' APIs and keeps no copy, so nothing can get out of step, and `corner backup` saves them with the app.
- **Sonarr, Radarr, Prowlarr:** `authenticationRequired` and the user in `/config/host`. It is no longer fixed in `compose.yml`. A step before the start (`sign-in`) writes "no login at home" into `config.xml` only when the app has no such setting yet: new installs, and existing ones once.
- **qBittorrent:** the home network's bypass switch. Its login stays corner's own, because Sonarr, Radarr and corner's steps sign in with it. The admin page shows it on request.
- **`corner up` never changes it back.**

| Who calls the apps | How it signs in | Affected when it's on |
|---|---|---|
| Hub, Seerr and Prowlarr → Sonarr, Radarr; corner's steps | API key | no |
| Sonarr, Radarr, corner's steps, hub → qBittorrent | user `admin` and corner's password | no |
| Docker health checks | `/ping`, and qBittorrent's sign-in page | no |
| The hub's links to Sonarr's and Radarr's queue (admins only) | the visitor's browser | the app's sign-in page comes first |

## Checks
- **Security:** Jellyfin admins only; changes only from the hub's own pages. Passwords are never in a page, a log or an error message. The hub's container now also gets Prowlarr's key and qBittorrent's password. If the `sign-in` step didn't run, an app would ask for a login nobody has, so it fails closed, and the admin page can still set one.
- **A forgotten login:** set a new one in the hub.
- **Existing users:** no change until an admin turns it on.

## Risks
- **An app update changes the login API.** The admin page then says which app refused; the API keys keep working.
- **qBittorrent bans an address for an hour after five wrong passwords.** Someone mistyping bans only their own device.

## Verification plan
- **Unit:** the hub's reads and changes against stand-ins that refuse what the real apps refuse; the `config.xml` step; `corner up` leaving the switch alone.
- **Smoke test (built hub):** who may see and change it, and that no password or key reaches a page.
- **CI, real apps at our versions** (`scripts/ci-check-sign-in.py`): all four start open; turned on through the hub, each asks for a login, refuses a wrong one and takes the right one; Sonarr and Radarr still reach qBittorrent; a restart and `corner up` keep it; turned off, they open again.
- **Owner on brook:** the checklist in the PR.

## Rollback
The same goes for putting an older release back. If sign-in was ever changed in the hub, Sonarr, Radarr and Prowlarr have `localhost` saved as their only allowed address. This version's `compose.yml` overrides that; an older one doesn't, and the apps would then refuse every visitor, the hub and each other. So clear it while they are stopped:

1. Turn sign-in off in the hub.
2. `corner down`
3. `sed -i '/<AllowedHosts>/d' /srv/corner/apps/series/config.xml`
4. `sed -i '/<AllowedHosts>/d' /srv/corner/apps/movies/config.xml`
5. `sed -i '/<AllowedHosts>/d' /srv/corner/apps/downloads/prowlarr/config.xml`
6. Put the older code in place, then `corner up`: compose fixes "no login at home" again.

Read in the apps' source, not tried on a server. T-027's rollback has to do the same.

## Out of scope
- Jellyfin, Seerr and Uptime Kuma always ask for a login; Homepage has none and shows only links.
- Signing in to the apps with a Jellyfin or hub account. HTTPS.
