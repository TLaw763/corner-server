"""What the downloads module's seerr step should have left behind (T-025 B,
D-029, D-030), read through Seerr's, Sonarr's and Radarr's APIs, then one
request from an admin and one from a user who isn't. Called by ci-core-up.sh
after Seerr is set up; prints ok:/FAIL: lines like it, exits 1 on any failure.

    python3 -I scripts/ci-check-seerr.py ENV_FILE SEERR_PORT SONARR_PORT RADARR_PORT

Needs Jellyfin users ci (admin, Seerr's owner) and ci-kid (not an admin).
Requests need TMDB (internet); nothing downloads (no indexers in CI).
Keys are read from the install's .env and never printed."""
import json
import sys
import time
import urllib.error
import urllib.request

env_file = sys.argv[1]
seerr_port, sonarr_port, radarr_port = (int(p) for p in sys.argv[2:5])
env = {}
for line in open(env_file, encoding="utf-8"):
    name, sep, value = line.strip().partition("=")
    if sep:
        env[name] = value.strip("'")
failed = False
DUNE, SEVERANCE = 438631, 95396   # TMDB ids
ADMIN, REQUEST = 2, 32
PENDING, APPROVED = 1, 2


def get(url, headers, method="GET", body=None):
    req = urllib.request.Request(url, method=method, headers=headers,
                                 data=None if body is None else json.dumps(body).encode())
    if body is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=60) as res:
        raw = res.read()
    return json.loads(raw) if raw.strip() else None


def seerr(path, method="GET", body=None, as_user=None):
    headers = {"X-Api-Key": env["CORNER_DOWNLOADS__SEERR_API_KEY"]}
    if as_user is not None:
        headers["X-Api-User"] = str(as_user)
    return get(f"http://127.0.0.1:{seerr_port}/api/v1/{path}", headers, method, body)


def arr(port, key, path):
    return get(f"http://127.0.0.1:{port}/api/v3/{path}", {"X-Api-Key": env[f"CORNER_{key}__API_KEY"]})


def check(message, test):
    global failed
    try:
        ok = bool(test())
    except (urllib.error.URLError, OSError, ValueError, KeyError, StopIteration, TypeError) as err:
        detail = err.read(300).decode("utf-8", "replace") if isinstance(err, urllib.error.HTTPError) else ""
        ok, message = False, f"{message} ({type(err).__name__}: {err} {detail})"
    print(("ok:   " if ok else "FAIL: ") + message)
    failed |= not ok


def make_request(body, user):
    """A request as this user, or {} (and a FAIL line) if Seerr refused it."""
    try:
        return seerr("request", "POST", body, as_user=user)
    except urllib.error.HTTPError as err:
        check(f"Seerr takes the request {body} ({err.code}: {err.read(300).decode('utf-8', 'replace')})", lambda: False)
        return {}


def eventually(test, tries=30):
    for _ in range(tries):
        if test():
            return True
        time.sleep(2)
    return False


check("Seerr's first-run setup is done", lambda: seerr("settings/public")["initialized"])
libs = {lib["name"]: lib["enabled"] for lib in seerr("settings/jellyfin/library")}
check("Seerr uses the Jellyfin libraries Shows and Movies", lambda: libs.get("Shows") and libs.get("Movies"))
check("Seerr links to Jellyfin for people (externalHostname)", lambda: seerr("settings/jellyfin")["externalHostname"].startswith("http://"))
sonarr = next(s for s in seerr("settings/sonarr") if s["hostname"] == "sonarr")
check("Seerr → Sonarr: default, HD-1080p, /data/media/tv, season folders, new seasons followed, search on approval",
      lambda: (sonarr["isDefault"], sonarr["activeProfileName"], sonarr["activeDirectory"], sonarr["enableSeasonFolders"],
               sonarr["monitorNewItems"], sonarr["preventSearch"]) == (True, "HD-1080p", "/data/media/tv", True, "all", False))
radarr = next(s for s in seerr("settings/radarr") if s["hostname"] == "radarr")
check("Seerr → Radarr: default, HD-1080p, /data/media/movies, minimum availability released",
      lambda: (radarr["isDefault"], radarr["activeProfileName"], radarr["activeDirectory"], radarr["minimumAvailability"],
               radarr["preventSearch"]) == (True, "HD-1080p", "/data/media/movies", "released", False))
check("Seerr's own test of Sonarr and Radarr passes",
      lambda: seerr("settings/sonarr/test", "POST", sonarr) and seerr("settings/radarr/test", "POST", radarr))
check("new Seerr users may request, without auto-approve (D-030)",
      lambda: seerr("settings/main")["defaultPermissions"] == REQUEST)
users = {u.get("jellyfinUsername"): u for u in seerr("user?take=100")["results"]}
check("Jellyfin admin ci is Seerr's owner (admin)", lambda: users["ci"]["permissions"] & ADMIN)
check("Jellyfin user ci-kid was imported and may request, not auto-approved",
      lambda: users["ci-kid"]["permissions"] == REQUEST)
if "ci" not in users or "ci-kid" not in users:
    sys.exit(1)

# An admin's request goes straight to Radarr.
movie = make_request({"mediaType": "movie", "mediaId": DUNE}, users["ci"]["id"])
check("an admin's request is approved at once", lambda: movie.get("status") == APPROVED)
check("… and Radarr has the movie, monitored, in /data/media/movies",
      lambda: eventually(lambda: any(m["tmdbId"] == DUNE and m["monitored"] and m["path"].startswith("/data/media/movies/")
                                     for m in arr(radarr_port, "MOVIES", "movie"))))

# ci-kid's request waits for an admin; once approved it reaches Sonarr.
show = make_request({"mediaType": "tv", "mediaId": SEVERANCE, "seasons": [1]}, users["ci-kid"]["id"])
check("ci-kid's request waits for an admin (D-030)", lambda: show.get("status") == PENDING)
time.sleep(3)
check("… and isn't in Sonarr yet", lambda: not any(s["tmdbId"] == SEVERANCE for s in arr(sonarr_port, "SERIES", "series")))
if show:
    seerr(f"request/{show['id']}/approve", "POST", as_user=users["ci"]["id"])


def season_one_only():
    found = [s for s in arr(sonarr_port, "SERIES", "series") if s["tmdbId"] == SEVERANCE]
    return found and {x["seasonNumber"]: x["monitored"] for x in found[0]["seasons"]}.get(1) and \
        not any(x["monitored"] for x in found[0]["seasons"] if x["seasonNumber"] != 1)


check("approved by ci: Sonarr has the show, season 1 only", lambda: eventually(season_one_only))
sys.exit(1 if failed else 0)
