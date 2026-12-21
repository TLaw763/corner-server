"""Seerr, through its API (T-025 B, D-029, D-030). Safe to run again: it
adds what's missing, sets back the few things corner manages (its Sonarr and
Radarr servers), and leaves the rest of Seerr's settings to the owner.

Needs Seerr's owner account, made by `corner logins set seerr` with a
Jellyfin admin login (D-029): until then it says so and skips. Then:
- Seerr uses the install's Jellyfin show and movie libraries;
- Sonarr and Radarr are its default servers: corner's quality profile, the
  library folders, search on approval, new seasons followed;
- every Jellyfin user can sign in to Seerr and request. Jellyfin admins are
  Seerr admins (their requests go straight through, and they approve
  others'); everyone else's requests wait for an admin (D-030);
- the first-run wizard is marked done, so Seerr's page opens to its home."""
import os

import downloadkit as dk
from corner import setupkit as kit

base = kit.local_url(kit.setting("seerr_port")) + "/api/v1"
headers = {"X-Api-Key": kit.setting("seerr_api_key")}


def api(method, path, body=None, timeout=60):
    return kit.request(method, base + path, body, headers, timeout=timeout)


def has_owner():
    try:
        api("GET", "/settings/main")
        return True
    except kit.HttpError as err:
        if err.status == 403:   # no owner account yet: the key has no one to act as
            return "no owner"
        raise


if kit.wait_until(has_owner, "Seerr") == "no owner":
    kit.skip("Seerr needs its owner account first: run once `corner logins set seerr` "
             "(a Jellyfin admin login), then corner up")

# corner's Jellyfin key tells Jellyfin's admins apart (D-030): without it they
# would be imported as ordinary users, and admin is only set at import.
jf_base, jf_key = kit.jellyfin()   # skips with the `corner logins set jellyfin` hint

public = api("GET", "/settings/public")
first_run = not public.get("initialized")

# Jellyfin: where to send people to watch, and which libraries count.
jellyfin = api("GET", "/settings/jellyfin")
web = f"http://{os.environ.get('CORNER_HOSTNAME', 'localhost')}.local:{jf_base.rsplit(':', 1)[1]}"
if not jellyfin.get("externalHostname"):
    api("POST", "/settings/jellyfin", {"externalHostname": web})
    kit.say(f"Seerr links to Jellyfin at {web}")
libraries = api("POST", "/settings/jellyfin/library/sync")
for lib in dk.libraries_to_enable(libraries):
    api("PUT", f"/settings/jellyfin/library/{lib['id']}", {"enabled": True})
    kit.say(f"Seerr uses the Jellyfin library {lib['name']}")
if not any(lib.get("enabled") for lib in api("GET", "/settings/jellyfin/library")):
    kit.fail("Jellyfin has no show or movie library for Seerr: the series/movies steps make them; "
             "check Jellyfin (Dashboard > Libraries), then run corner up")

# Sonarr and Radarr as Seerr's default servers.
servers = []
for module in dk.media_on():
    app = dk.SEERR_URL_FOR[module]
    key = kit.setting("api_key", module)
    if not key:
        kit.fail(f"no {app.capitalize()} API key: run corner up again (it makes one)")
    probe = {"hostname": app, "port": 8989 if module == "series" else 7878, "apiKey": key,
             "useSsl": False, "baseUrl": ""}
    api("POST", f"/settings/{app}/test", probe)   # Seerr reaches the app
    want = dk.QUALITY_PROFILES[kit.setting("quality", module) or "1080p"]
    # Profiles and tags from the app itself: Seerr answers from a cache, which
    # misses what the steps before this one just made.
    def arr(path):
        return kit.request("GET", f"{kit.local_url(kit.setting('port', module))}/api/v3/{path}", headers={"X-Api-Key": key})
    profiles = arr("qualityprofile")
    profile = next((p for p in profiles if p["name"] == want), None)
    if profile is None:
        kit.fail(f"{app.capitalize()} has no '{want}' quality profile: was it renamed or deleted?")
    saved = api("GET", f"/settings/{app}")
    existing = next((s for s in saved if s.get("hostname") == app and not s.get("is4k")), None)
    anime = None
    if module == "series" and dk.ANIME in dk.modules_on():
        # Seerr knows anime by TMDB's keyword; its requests get their own folder, tag and profile (T-026).
        name = dk.ANIME_PROFILES.get(kit.setting("audio", dk.ANIME) or "any", want)
        anime = (next((p for p in profiles if p["name"] == name), None),
                 next((t["id"] for t in arr("tag") if t["label"].lower() == dk.ANIME), None))
        if None in anime:
            kit.fail(f"Sonarr has no '{name}' profile or no anime tag: the anime module's sonarr step makes them; "
                     "run corner up again")
    item = dk.seerr_server(module, key, profile, existing, anime)
    if existing is None:
        api("POST", f"/settings/{app}", item)
        kit.say(f"Seerr sends {'shows' if module == 'series' else 'movies'} to {app.capitalize()} ({want})")
    elif dk.server_differs(existing, item):
        # The id goes in the address only: Seerr refuses it in the body.
        api("PUT", f"/settings/{app}/{existing['id']}", {k: v for k, v in item.items() if k != "id"})
        kit.say(f"Seerr's {app.capitalize()} server set back to corner's settings")
    servers.append(app.capitalize())

# Who may request (D-030). On the first run only: later the owner decides in Seerr.
if first_run:
    api("POST", "/settings/main", {"defaultPermissions": dk.SEERR_REQUEST, "partialRequestsEnabled": True})
    kit.say("new Seerr users may request; their requests wait for an admin")

# Every Jellyfin user, imported; Jellyfin admins become Seerr admins.
jf_admins = {user["Id"].replace("-", "").lower()
             for user in kit.request("GET", f"{jf_base}/Users", headers=kit.jellyfin_headers(jf_key))
             if (user.get("Policy") or {}).get("IsAdministrator")}
seerr_users = api("GET", "/user?take=1000").get("results", [])
missing = dk.users_to_import(api("GET", "/settings/jellyfin/users"), seerr_users)
if missing:
    created = api("POST", "/user/import-from-jellyfin", {"jellyfinUserIds": missing})
    for user in created:
        admin = (user.get("jellyfinUserId") or "").replace("-", "").lower() in jf_admins
        if admin:
            api("POST", f"/user/{user['id']}/settings/permissions", {"permissions": dk.SEERR_ADMIN})
        kit.say(f"Seerr user {user.get('displayName') or user.get('jellyfinUsername')}"
                + (" (admin: approves requests)" if admin else " (requests wait for an admin)"))

if first_run:
    api("POST", "/settings/initialize")
    kit.say("Seerr's first-run setup marked done")

kit.done(f"Seerr ready: requests go to {' and '.join(servers) or 'no app'}; "
         f"{len(seerr_users) + len(missing)} users")
