"""What the downloads module's setup steps should have left behind (T-025),
read through qBittorrent's, Prowlarr's, Sonarr's and Radarr's APIs. Called by
ci-core-up.sh after the second `corner up`; prints ok:/FAIL: lines like it,
exits 1 on any failure.

    python3 -I scripts/ci-check-downloads.py ENV_FILE QBIT_PORT PROWLARR_PORT SONARR_PORT RADARR_PORT

Keys and the password are read from the install's .env and never printed."""
import http.cookiejar
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

env_file = sys.argv[1]
qbit_port, prowlarr_port, sonarr_port, radarr_port = (int(p) for p in sys.argv[2:6])
env = {}
for line in open(env_file, encoding="utf-8"):
    name, sep, value = line.strip().partition("=")
    if sep:
        env[name] = value.strip("'")
failed = False
TEST_INDEXER = "corner CI test indexer"   # scripts/fixtures/prowlarr-corner-ci.yml


def get(url, headers=None, method="GET", body=None):
    req = urllib.request.Request(url, method=method, headers=headers or {},
                                 data=None if body is None else json.dumps(body).encode())
    if body is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=60) as res:
        raw = res.read()
    return json.loads(raw) if raw.strip() else None


def check(message, test):
    global failed
    try:
        ok = bool(test())
    except (urllib.error.URLError, OSError, ValueError, KeyError, StopIteration) as err:
        ok, message = False, f"{message} ({type(err).__name__}: {err})"
    print(("ok:   " if ok else "FAIL: ") + message)
    failed |= not ok


# qBittorrent: corner's password signs in; settings and categories.
jar = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
qbit = f"http://127.0.0.1:{qbit_port}/api/v2"


def qbit_login(password):
    data = urllib.parse.urlencode({"username": "admin", "password": password}).encode()
    try:
        with jar.open(urllib.request.Request(qbit + "/auth/login", data=data), timeout=30) as res:
            return res.status in (200, 204) and res.read().strip() in (b"", b"Ok.")
    except urllib.error.HTTPError:
        return False


def qbit_get(path):
    with jar.open(qbit + path, timeout=30) as res:
        return json.loads(res.read())


check("qBittorrent signs in with corner's password", lambda: qbit_login(env["CORNER_DOWNLOADS__QBIT_PASSWORD"]))
prefs = qbit_get("/app/preferences")
check("qBittorrent: seeding stops at ratio 2, 7 days or 24 h idle, then stops (not removes)",
      lambda: (prefs["max_ratio_enabled"], prefs["max_ratio"], prefs["max_seeding_time"],
               prefs["max_inactive_seeding_time"], prefs["max_ratio_act"]) == (True, 2, 7 * 1440, 24 * 60, 0))
check("qBittorrent: queue 3 downloads, 7 seeding, 10 active",
      lambda: (prefs["queueing_enabled"], prefs["max_active_downloads"], prefs["max_active_uploads"],
               prefs["max_active_torrents"]) == (True, 3, 7, 10))
check("qBittorrent: downloads under /data/media/downloads, category decides the folder, UPnP off",
      lambda: prefs["save_path"].rstrip("/") == "/data/media/downloads" and prefs["auto_tmm_enabled"]
      and not prefs["temp_path_enabled"] and not prefs["upnp"])
cats = qbit_get("/torrents/categories")
check("qBittorrent: categories tv and movies in downloads/",
      lambda: cats["tv"]["savePath"].rstrip("/") == "/data/media/downloads/tv"
      and cats["movies"]["savePath"].rstrip("/") == "/data/media/downloads/movies")

# Prowlarr: FlareSolverr, the apps, the site's indexer.
pkey = {"X-Api-Key": env["CORNER_DOWNLOADS__PROWLARR_API_KEY"]}


def prowlarr(path, method="GET", body=None):
    return get(f"http://127.0.0.1:{prowlarr_port}/api/v1/{path}", pkey, method, body)


def refused_without_key():
    try:
        get(f"http://127.0.0.1:{prowlarr_port}/api/v1/system/status")
    except urllib.error.HTTPError as err:
        return err.code == 401
    return False


check("Prowlarr answers only with corner's key", refused_without_key)
flare = next(t["id"] for t in prowlarr("tag") if t["label"] == "flaresolverr")
proxy = next(p for p in prowlarr("indexerProxy") if p["implementation"] == "FlareSolverr")


def tested(path, item):
    prowlarr(path, "POST", item)   # raises on a failed test
    return True


check("Prowlarr: FlareSolverr proxy for the flaresolverr tag (Prowlarr's own test passes)",
      lambda: flare in proxy["tags"] and tested("indexerProxy/test", proxy))
apps = {a["implementation"]: a for a in prowlarr("applications")}
for app in ("Sonarr", "Radarr"):
    check(f"Prowlarr: {app} as an app, Full Sync (Prowlarr's test passes)",
          lambda app=app: apps[app]["syncLevel"] == "fullSync" and tested("applications/test", apps[app]))
indexer = next((i for i in prowlarr("indexer") if i["name"] == TEST_INDEXER), None)
check("Prowlarr: the site's indexer added from site.toml, through FlareSolverr (cloudflare_indexers)",
      lambda: indexer is not None and indexer["enable"] and flare in indexer["tags"])

# Sonarr and Radarr: qBittorrent as download client; the indexer reached them.
for app, port, key, category in (("Sonarr", sonarr_port, "SERIES", "tv"), ("Radarr", radarr_port, "MOVIES", "movies")):
    headers = {"X-Api-Key": env[f"CORNER_{key}__API_KEY"]}

    def arr(path, method="GET", body=None, port=port, headers=headers):
        return get(f"http://127.0.0.1:{port}/api/v3/{path}", headers, method, body)

    def client_ok(arr=arr, category=category):
        # Sonarr has a second one for anime (T-026, ci-check-anime.py).
        client, fields = next((c, f) for c in arr("downloadclient") if c["implementation"] == "QBittorrent"
                              for f in [{x["name"]: x.get("value") for x in c["fields"]}]
                              if category in (f.get("tvCategory"), f.get("movieCategory")))
        arr("downloadclient/test", "POST", client)   # raises on a failed test
        return (fields["host"], fields.get("tvCategory") or fields.get("movieCategory")) == ("qbittorrent", category) \
            and client["removeCompletedDownloads"]

    check(f"{app}: qBittorrent as download client, category {category}, removes finished ({app}'s test passes)", client_ok)
    check(f"{app}: imports as hard links, handles finished downloads",
          lambda arr=arr: arr("config/mediamanagement")["copyUsingHardlinks"]
          and arr("config/downloadclient")["enableCompletedDownloadHandling"])

    def synced(arr=arr):
        for _ in range(30):   # Prowlarr syncs in the background
            if any(i["name"].startswith(TEST_INDEXER) for i in arr("indexer")):
                return True
            time.sleep(2)
        return False

    check(f"{app}: has the site's indexer through Prowlarr", synced)

sys.exit(1 if failed else 0)
