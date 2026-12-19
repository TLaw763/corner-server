"""What the series module's setup steps should have left behind (T-024), read
through Sonarr's and Jellyfin's APIs. Called by ci-core-up.sh after the second
`corner up`; prints ok:/FAIL: lines like it, exits 1 on any failure.

    python3 -I scripts/ci-check-series.py ENV_FILE SONARR_PORT JELLYFIN_PORT

Keys are read from the install's .env and never printed."""
import json
import sys
import urllib.error
import urllib.request

env_file, sonarr_port, jellyfin_port = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
env = {}
for line in open(env_file, encoding="utf-8"):
    name, sep, value = line.strip().partition("=")
    if sep:
        env[name] = value.strip("'")
sonarr_key = env["CORNER_SERIES__API_KEY"]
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


def sonarr(path, method="GET", body=None):
    return get(f"http://127.0.0.1:{sonarr_port}/api/v3/{path}", {"X-Api-Key": sonarr_key}, method, body)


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
        get(f"http://127.0.0.1:{sonarr_port}/api/v3/system/status", {})
    except urllib.error.HTTPError as err:
        return err.code == 401
    return False


def x264_on_1080p():
    fmt = next(f for f in sonarr("customformat") if f["name"] == "x264")
    profile = next(p for p in sonarr("qualityprofile") if p["name"] == "HD-1080p")
    scored = any(i["format"] == fmt["id"] and i["score"] == 100 for i in profile["formatItems"])
    remux = any(i["allowed"] and "Remux" in json.dumps(i) for i in profile["items"])
    return scored and not remux


def connection_tested():
    found = next(n for n in sonarr("notification") if n["implementation"] == "MediaBrowser")
    sonarr("notification/test", "POST", found)   # raises on a failed test
    return True


host = sonarr("config/host")
check("Sonarr answers only with corner's key", no_key_refused)
check("Sonarr: root folder /data/media/tv",
      lambda: any(r["path"].rstrip("/") == "/data/media/tv" for r in sonarr("rootfolder")))
check("Sonarr: HD-1080p prefers x264 (+100), no Remux allowed", x264_on_1080p)
check("Sonarr: sign-in only for visitors from outside the home network",
      lambda: (host["authenticationMethod"], host["authenticationRequired"]) == ("forms", "disabledForLocalAddresses"))
check("Jellyfin: Shows library on /data/media/tv", lambda: any(
    f["Name"] == "Shows" and "/data/media/tv" in f["Locations"]
    for f in get(f"http://127.0.0.1:{jellyfin_port}/Library/VirtualFolders",
                 {"Authorization": f'MediaBrowser Token="{jf_key}"'})))
check("Sonarr tells Jellyfin (connection saved; Sonarr's own test passes)", connection_tested)
sys.exit(1 if failed else 0)
