"""The download apps' sign-in, switched through the hub against the real apps
(T-046). Called by ci-core-up.sh in three phases, with a `corner up` between
the first two; prints ok:/FAIL: lines, exits 1 on any failure.

    python3 -I scripts/ci-check-sign-in.py on|kept|off ENV_FILE HUB_URL SONARR_PORT RADARR_PORT PROWLARR_PORT QBIT_PORT

on: starts off, turn all four on.  kept: corner up changed nothing.  off: turn them off.
This machine reaches the apps from a private address, as a home network would.
Not for qBittorrent, which never trusts Docker's own addresses: there the
setting itself is read. Keys come from the install's .env and are never printed."""
import http.cookiejar
import json
import sys
import urllib.error
import urllib.parse
import urllib.request

phase, env_file, hub = sys.argv[1:4]
PORTS = dict(zip(("sonarr", "radarr", "prowlarr", "qbittorrent"), sys.argv[4:8]))
KEYS = {"sonarr": "CORNER_SERIES__API_KEY", "radarr": "CORNER_MOVIES__API_KEY", "prowlarr": "CORNER_DOWNLOADS__PROWLARR_API_KEY"}
PASSWORD = {"sonarr": "ci-sonarr-Pass-1", "radarr": "ci-radarr-Pass-2", "prowlarr": "ci-prowlarr-Pass-3"}
env = {}
for line in open(env_file, encoding="utf-8"):
    name, sep, value = line.strip().partition("=")
    if sep:
        env[name] = value.strip("'")
failed = False


def check(message, test):
    global failed
    try:
        ok = bool(test())
    except (OSError, ValueError, KeyError, StopIteration, TypeError) as err:
        ok, message = False, f"{message} ({type(err).__name__}: {err})"
    print(("ok:   " if ok else "FAIL: ") + message, flush=True)
    failed |= not ok


def browser():
    """Its own cookies: open(url, form or JSON, method) -> (final URL, status, text)."""
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def go(url, data=None, headers=None, method=None):
        try:
            with opener.open(urllib.request.Request(url, data=data, headers=headers or {}, method=method), timeout=60) as res:
                return res.geturl(), res.status, res.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as err:
            with err:
                return err.geturl(), err.code, err.read().decode("utf-8", "replace")
    return go


me = browser()


def ask_hub(method, path, body=None):
    _, status, text = me(hub + path, None if body is None else json.dumps(body).encode(),
                         {"Origin": hub, "Content-Type": "application/json"}, method)
    return status, json.loads(text or "null")


def states():
    return {a["id"]: (a["on"], a["user"]) for a in ask_hub("GET", "/api/admin/sign-in")[1]["apps"]}


def app(name, path="/"):
    return f"http://127.0.0.1:{PORTS[name]}{path}"


def asks(name):
    """Whether a visitor without a login lands on the app's sign-in page."""
    return urllib.parse.urlparse(browser()(app(name))[0]).path == "/login"


def lets_in(name, user, password):
    go = browser()
    go(app(name, "/login"), urllib.parse.urlencode({"username": user, "password": password}).encode())
    return urllib.parse.urlparse(go(app(name))[0]).path != "/login"


def api(name, path):
    version = "v1" if name == "prowlarr" else "v3"
    with urllib.request.urlopen(urllib.request.Request(app(name, f"/api/{version}{path}"), headers={"X-Api-Key": env[KEYS[name]]}), timeout=60) as res:
        return json.loads(res.read())


def client_works(name):
    """Sonarr or Radarr still signs in to qBittorrent."""
    saved = next(c for c in api(name, "/downloadclient") if c["implementation"] == "QBittorrent")
    req = urllib.request.Request(app(name, "/api/v3/downloadclient/test"), json.dumps(saved).encode(),
                                 {"X-Api-Key": env[KEYS[name]], "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60):   # raises when the test fails (400)
        return True   # Sonarr says 200, Radarr 204


def qbit_open_at_home():
    go = browser()
    go(app("qbittorrent", "/api/v2/auth/login"),
       urllib.parse.urlencode({"username": "admin", "password": env["CORNER_DOWNLOADS__QBIT_PASSWORD"]}).encode())
    prefs = json.loads(go(app("qbittorrent", "/api/v2/app/preferences"))[2])
    return prefs["bypass_auth_subnet_whitelist_enabled"] and "192.168.0.0/16" in prefs["bypass_auth_subnet_whitelist"]


def check_on():
    check("the hub says all four ask for a login", lambda: states() == {
        "sonarr": (True, "ci-sonarr"), "radarr": (True, "ci-radarr"), "prowlarr": (True, "ci-prowlarr"), "qbittorrent": (True, "admin")})
    for name, password in PASSWORD.items():
        check(f"{name}: a visitor gets the sign-in page", lambda: asks(name))
        check(f"{name}: a wrong password doesn't get in, the right one does",
              lambda: not lets_in(name, f"ci-{name}", "wrong-Pass-0") and lets_in(name, f"ci-{name}", password))
        check(f"{name}: its API key still works", lambda: api(name, "/system/status")["appName"].lower() == name)
    check("qBittorrent: no way around its login from home", lambda: not qbit_open_at_home())
    for name in ("sonarr", "radarr"):
        check(f"{name} still reaches qBittorrent", lambda: client_works(name))
    check("the hub still reads the downloads", lambda: ask_hub("GET", "/api/activity")[1]["problems"] == [])


check("signed in to the hub as an admin", lambda: ask_hub("POST", "/api/auth/login", {"username": "ci", "password": "ci-pass"})[0] == 200)
if phase == "on":
    check("all four start without a login at home",
          lambda: {k: v[0] for k, v in states().items()} == dict.fromkeys(PORTS, False) and qbit_open_at_home())
    for name in PASSWORD:
        check(f"{name}: opens without a login", lambda: not asks(name))
        check(f"{name}: turned on through the hub",
              lambda: ask_hub("PUT", "/api/admin/sign-in", {"app": name, "on": True, "username": f"ci-{name}", "password": PASSWORD[name]})[0] == 200)
    check("qBittorrent: turned on through the hub", lambda: ask_hub("PUT", "/api/admin/sign-in", {"app": "qbittorrent", "on": True})[0] == 200)
    check_on()
elif phase == "kept":
    check_on()
else:
    for name in PORTS:
        check(f"{name}: turned off through the hub", lambda: ask_hub("PUT", "/api/admin/sign-in", {"app": name, "on": False})[0] == 200)
    check("the hub says none asks for a login", lambda: {k: v[0] for k, v in states().items()} == dict.fromkeys(PORTS, False))
    for name in PASSWORD:
        check(f"{name}: opens without a login again", lambda: not asks(name))
    check("qBittorrent: open at home again", qbit_open_at_home)
sys.exit(1 if failed else 0)
