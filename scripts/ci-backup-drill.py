"""Backup and restore against the real apps (T-042): start a throwaway install,
back it up while it runs, change things, restore, undo, then lose the whole data
folder and restore onto an empty one. Prints ok:/FAIL: lines, exits 1 on any failure.

    python3 scripts/ci-backup-drill.py HUB_IMAGE:TAG

CI only: it starts real containers and turns on a systemd user timer for the
account it runs as. That account needs lingering on (the workflow does it), and
one Sonarr lookup needs the internet."""
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

if os.environ.get("CI") != "true":
    sys.exit("this starts containers and changes the account's systemd timers: CI only (CI=true)")
REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "cli"))
from corner import backup, jellyfin, kuma, nightly, seerr  # noqa: E402
from corner.site import load_site, read_env  # noqa: E402
from corner.up import Stack  # noqa: E402

image, tag = sys.argv[1].rsplit(":", 1)
tmp = Path(tempfile.mkdtemp())
data, media = tmp / "data", tmp / "media"
site_file = data / "site.toml"
PORTS = {"hub": 18081, "jellyfin": 18096, "homepage": 13000, "kuma": 13001, "sonarr": 18989, "radarr": 17878,
         "qbit": 18080, "peer": 16881, "prowlarr": 19696, "seerr": 15055}
JF, HUB, SEERR = (f"http://127.0.0.1:{PORTS[p]}" for p in ("jellyfin", "hub", "seerr"))
SITE_TOML = f"""[site]
name = "CI backup"
data_dir = "{data}"
compose_project = "corner-ci-backup"

[core]
hub_image = "{image}"
hub_tag = "{tag}"
hub_port = {PORTS["hub"]}
jellyfin_port = {PORTS["jellyfin"]}
homepage_port = {PORTS["homepage"]}
kuma_port = {PORTS["kuma"]}
media_dir = "{media}"
min_free_gb = 1
warn_free_gb = 1

[modules.series]
port = {PORTS["sonarr"]}

[modules.movies]
port = {PORTS["radarr"]}

[modules.downloads]
qbit_port = {PORTS["qbit"]}
peer_port = {PORTS["peer"]}
prowlarr_port = {PORTS["prowlarr"]}
seerr_port = {PORTS["seerr"]}
"""
DATABASES = ("hub/hub.db", "jellyfin/data/data/jellyfin.db", "uptime-kuma/kuma.db", "series/sonarr.db",
             "movies/radarr.db", "downloads/prowlarr/prowlarr.db", "downloads/seerr/db/db.sqlite3")
SEVERANCE = 95396   # TMDB id
KUMA_PASSWORD = "drill-Pass-1234"
failed = False
started = time.monotonic()
key = cookie = ""


def head(text):
    print(f"== {text}  [{time.monotonic() - started:.0f} s]", flush=True)


def check(message, test):
    global failed
    try:
        ok = bool(test())
    except Exception as err:   # a surprise is a failed check, and the rest still runs
        ok, message = False, f"{message} ({type(err).__name__}: {err})"
    print(("ok:   " if ok else "FAIL: ") + message, flush=True)
    failed |= not ok


def corner(*args, must=True):
    done = subprocess.run([str(REPO / "cli/bin/corner"), *args, "--site", str(site_file)], capture_output=True, text=True)
    out = done.stdout + done.stderr
    if must and done.returncode:
        print(out)
        sys.exit(f"corner {args[0]} failed (exit {done.returncode})")
    return out


def call(url, headers=None, method="GET", body=None):
    """(parsed answer, response headers)"""
    req = urllib.request.Request(url, method=method, headers=dict(headers or {}),
                                 data=None if body is None else json.dumps(body).encode())
    if body is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=60) as res:
        raw = res.read()
        return (json.loads(raw) if raw.strip() else None), res.headers


def tries(action, times=20, wait=2):
    for left in reversed(range(times)):
        try:
            return action()
        except OSError:   # URLError and HTTPError too: the app isn't ready yet
            if not left:
                raise
            time.sleep(wait)


def env(name):
    return read_env(data / ".env").get(name)


def jf(path, method="GET", body=None):
    return call(f"{JF}/{path}", {"Authorization": f'MediaBrowser Token="{key}"'}, method, body)[0]


def sonarr(path, method="GET", body=None):
    return call(f"http://127.0.0.1:{PORTS['sonarr']}/api/v3/{path}", {"X-Api-Key": env("CORNER_SERIES__API_KEY")}, method, body)[0]


def hub(path, method="GET", body=None):
    return call(f"{HUB}{path}", {"Cookie": cookie, "Origin": HUB}, method, body)[0]


def sign_in():
    who = {"username": "ci", "password": "ci-pass"}
    headers = tries(lambda: call(f"{HUB}/api/auth/login", {"Origin": HUB}, "POST", who))[1]
    return "; ".join(c.split(";")[0] for c in headers.get_all("Set-Cookie"))


def wizard():
    """Jellyfin's first-run wizard, as a person would click it."""
    language = {"UICulture": "en-US", "MetadataCountryCode": "US", "PreferredMetadataLanguage": "en"}
    call(f"{JF}/Startup/Configuration", None, "POST", language)
    call(f"{JF}/Startup/User")
    call(f"{JF}/Startup/User", None, "POST", {"Name": "ci", "Password": "ci-pass"})
    call(f"{JF}/Startup/Complete", None, "POST")


def users():
    return {u["Name"] for u in jf("Users")}


def shows():
    return {s["tmdbId"] for s in sonarr("series")}


def theme():
    return hub("/api/admin/themes")["active"]


def check_as_backed_up():
    check("Jellyfin has the users of the backup", lambda: users() == {"ci", "before"})
    check("Sonarr has the show of the backup", lambda: shows() == {SEVERANCE})
    check("the hub has the theme of the backup", lambda: theme() == "drill")


def logins(*words):
    out = corner("logins", "--check", must=False)
    return all(w in out for w in words)


def systemctl(*args):
    return subprocess.run(["env", f"XDG_RUNTIME_DIR=/run/user/{os.getuid()}", "systemctl", "--user", *args]).returncode == 0


def run():
    global key, cookie
    media.mkdir()
    data.mkdir()
    site_file.write_text(SITE_TOML)

    head("corner up, accounts in Jellyfin and Seerr, corner up again")
    out = corner("up")
    check("the nightly backup is turned on", lambda: "nightly backup on" in out)
    tries(wizard)
    site = load_site(site_file)
    jellyfin.set_login(site, JF, "ci", "ci-pass")
    key = env("CORNER_CORE__JELLYFIN_API_KEY")
    seerr.set_owner(SEERR, seerr.saved_key(data), JF, "ci", "ci-pass")
    corner("up")
    cookie = sign_in()

    head("something to lose: a Jellyfin user, a Sonarr show, a hub theme")
    jf("Users/New", "POST", {"Name": "before", "Password": "x-before"})
    found = next(s for s in tries(lambda: sonarr("series/lookup?term=severance")) if s["tmdbId"] == SEVERANCE)
    sonarr("series", "POST", {**found, "monitored": False, "addOptions": {"searchForMissingEpisodes": False},
                              "qualityProfileId": sonarr("qualityprofile")[0]["id"],
                              "rootFolderPath": sonarr("rootfolder")[0]["path"]})
    colours = json.loads((REPO / "hub/src/core/themes/corner.json").read_text())
    hub("/api/admin/themes", "POST", {**colours, "id": "drill", "name": "Drill"})
    hub("/api/admin/theme", "PUT", {"id": "drill"})
    check_as_backed_up()

    head("corner backup while everything runs")
    out = corner("backup")
    print(out)
    check("nothing left out, every database fully checked", lambda: "warn:" not in out)
    check("the services kept running", lambda: "exited" not in corner("status"))
    name = re.search(r"(manual-\S+)\.tar\.gz", out).group(1)
    archive = data / "backups" / f"{name}.tar.gz"
    names = backup.read_archive(archive)[1]
    check("all seven databases are in it", lambda: {f"apps/{d}" for d in DATABASES} <= names)
    unwanted = [n for n in names if re.search(r"\.env$|session\.key|/logs?(/|$)|-(wal|shm)$", n)]
    check(f"no .env, session key, logs or -wal files in it {unwanted[:5] or ''}", lambda: not unwanted)
    print("  the largest files saved (anything here that an app makes again belongs in [backup] skip):")
    with tarfile.open(archive) as tar:
        for m in sorted(tar.getmembers(), key=lambda m: -m.size)[:12]:
            print(f"    {m.size / 1024:8.0f} KB  {m.name}")

    head("the nightly run, as systemd starts it")
    unit = nightly.unit_name(site)
    check("the timer is waiting", lambda: systemctl("is-active", f"{unit}.timer"))
    check("its service makes a nightly backup",
          lambda: systemctl("start", f"{unit}.service") and list((data / "backups").glob("nightly-*.tar.gz")))
    doctor = corner("doctor", must=False)
    for line in ("last backup nightly-", "nightly backup is on", "backups are only on this machine"):
        check(f"corner doctor says: {line}", lambda: line in doctor)

    head("changes after the backup, then corner restore")
    jf("Users/New", "POST", {"Name": "after", "Password": "x-after"})
    sonarr(f"series/{sonarr('series')[0]['id']}", "DELETE")
    hub("/api/admin/theme", "PUT", {"id": "corner"})
    secrets = (data / ".env").read_bytes()
    print(corner("restore", name, "--yes"))
    check_as_backed_up()   # with the cookie from before: the hub's session key stayed
    check(".env is as it was", lambda: (data / ".env").read_bytes() == secrets)
    check("corner's saved logins still work", lambda: logins("login works", "key works"))

    head("corner restore --undo")
    corner("restore", "--undo", "--yes")
    check("the later user is back", lambda: users() == {"ci", "before", "after"})
    check("Sonarr's show is gone again", lambda: shows() == set())
    check("the hub has its later theme", lambda: theme() == "corner")

    head("a new disk: only a copy of the backup is left")
    corner("down")
    copy = tmp / "copy.tar.gz"
    shutil.copy(archive, copy)
    data.rename(tmp / "lost")
    data.mkdir()
    site_file.write_text(SITE_TOML)
    out = corner("restore", str(copy), "--yes", must=False)   # what comes after says more than stopping here
    print(out)
    check("corner restore finished", lambda: "problem" not in out and "Radarr download through qBittorrent" in out)
    print("  sign-ins qBittorrent refused (Sonarr and Radarr start with the old password):")
    for log in data.glob("apps/downloads/qbittorrent/qBittorrent/logs/*.log"):
        lines = [line for line in log.read_text(errors="replace").splitlines() if "login failure" in line]
        print("\n".join(f"    {line}" for line in lines[-15:]))
    check("new secrets were made", lambda: env("CORNER_SERIES__API_KEY") and (data / ".env").read_bytes() != secrets)
    cookie = sign_in()
    check_as_backed_up()
    jellyfin.set_login(site, JF, "ci", "ci-pass")
    check("corner logins set jellyfin finds the same key again", lambda: env("CORNER_CORE__JELLYFIN_API_KEY") == key)
    reset = subprocess.run(Stack(data).cmd("exec", "-T", kuma.SERVICE, "node", "extra/reset-password.js",
                                           f"--new-password={KUMA_PASSWORD}"),
                           capture_output=True, text=True, timeout=90, stdin=subprocess.DEVNULL)
    check("Kuma's password can be reset in its container", lambda: "Password reset successfully" in reset.stdout)
    kuma.set_login(site, Stack(data), kuma.DEFAULT_USER, KUMA_PASSWORD)
    out = corner("up")
    check("corner up skips no setup step", lambda: "skipped" not in out and "Seerr ready" in out)
    check("every login works", lambda: logins("login works", "key works", "corner's key works"))

    head("nightly off again")
    site_file.write_text(site_file.read_text().replace("[core]\n", "[core]\nbackup_nightly = false\n"))
    corner("up")
    check("the timer is gone", lambda: not nightly.is_on(site) and not systemctl("is-active", f"{unit}.timer"))
    head("done")


try:
    run()
finally:
    if (data / "compose.generated.yml").is_file():
        corner("down", must=False)
    shutil.rmtree(tmp, ignore_errors=True)
sys.exit(1 if failed else 0)
