"""What the series or movies module's setup steps should have left behind
(T-024), read through Sonarr's or Radarr's and Jellyfin's APIs. Called by
ci-core-up.sh after the second `corner up`; prints ok:/FAIL: lines like it,
exits 1 on any failure.

    python3 -I scripts/ci-check-arr.py series|movies ENV_FILE APP_PORT JELLYFIN_PORT

Keys are read from the install's .env and never printed."""
import json
import sys
import urllib.error
import urllib.request

KINDS = {
    #         app       folder                library   Jellyfin type
    "series": ("Sonarr", "/data/media/tv", "Shows", "tvshows"),
    "movies": ("Radarr", "/data/media/movies", "Movies", "movies"),
}
kind, env_file, app_port, jellyfin_port = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
app, root, library, collection = KINDS[kind]
env = {}
for line in open(env_file, encoding="utf-8"):
    name, sep, value = line.strip().partition("=")
    if sep:
        env[name] = value.strip("'")
app_key = env[f"CORNER_{kind.upper()}__API_KEY"]
jf_key = env["CORNER_CORE__JELLYFIN_API_KEY"]
failed = False


def get(url, headers, method="GET", body=None):
    req = urllib.request.Request(url, method=method, headers=headers,
                                 data=None if body is None else json.dumps(body).encode())
    if body is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=30) as res:
        raw = res.read()
    return json.loads(raw) if raw.strip() else None


def arr(path, method="GET", body=None):
    return get(f"http://127.0.0.1:{app_port}/api/v3/{path}", {"X-Api-Key": app_key}, method, body)


def check(message, test):
    global failed
    try:
        ok = bool(test())
    except (urllib.error.URLError, OSError, ValueError, KeyError, StopIteration) as err:
        ok, message = False, f"{message} ({type(err).__name__}: {err})"
    print(("ok:   " if ok else "FAIL: ") + message)
    failed |= not ok


def no_key_refused():
    try:
        get(f"http://127.0.0.1:{app_port}/api/v3/system/status", {})
    except urllib.error.HTTPError as err:
        return err.code == 401
    return False


def x264_on_1080p():
    fmt = next(f for f in arr("customformat") if f["name"] == "x264")
    profile = next(p for p in arr("qualityprofile") if p["name"] == "HD-1080p")
    scored = any(i["format"] == fmt["id"] and i["score"] == 100 for i in profile["formatItems"])
    remux = any(i["allowed"] and "Remux" in json.dumps(i) for i in profile["items"])
    return scored and not remux


def connection_tested():
    found = next(n for n in arr("notification") if n["implementation"] == "MediaBrowser")
    arr("notification/test", "POST", found)   # raises on a failed test
    return True


def library_on_root():
    folders = get(f"http://127.0.0.1:{jellyfin_port}/Library/VirtualFolders",
                  {"Authorization": f'MediaBrowser Token="{jf_key}"'})
    return any(f["Name"] == library and f.get("CollectionType") == collection and root in f["Locations"]
               for f in folders)


host = arr("config/host")
check(f"{app} answers only with corner's key", no_key_refused)
check(f"{app}: root folder {root}",
      lambda: any(r["path"].rstrip("/") == root for r in arr("rootfolder")))
check(f"{app}: HD-1080p prefers x264 (+100), no Remux allowed", x264_on_1080p)
check(f"{app}: sign-in only for visitors from outside the home network",
      lambda: (host["authenticationMethod"], host["authenticationRequired"]) == ("forms", "disabledForLocalAddresses"))
if kind == "series":
    check("Sonarr renames episodes as they arrive (T-062)", lambda: arr("config/naming")["renameEpisodes"])
check(f"Jellyfin: {library} library ({collection}) on {root}", library_on_root)
check(f"{app} tells Jellyfin (connection saved; {app}'s own test passes)", connection_tested)
sys.exit(1 if failed else 0)
