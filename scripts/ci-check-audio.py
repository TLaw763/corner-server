"""Anime audio through the hub against real Seerr and Sonarr (T-039). Needs
ci-check-anime.py's Frieren in Sonarr, site audio = "dub", and Jellyfin users
ci (admin) and ci-kid (not). Prints ok:/FAIL: lines, exits 1 on any failure.

    python3 -I scripts/ci-check-audio.py ENV_FILE HUB_URL SEERR_PORT SONARR_PORT

Keys are read from the install's .env and never printed."""
import http.cookiejar
import json
import sys
import urllib.error
import urllib.parse
import urllib.request

env_file, hub, seerr_port, sonarr_port = sys.argv[1:5]
env = {}
for line in open(env_file, encoding="utf-8"):
    name, sep, value = line.strip().partition("=")
    if sep:
        env[name] = value.strip("'")
failed = False
FRIEREN, VENDING = 209867, 207564   # TMDB ids


def api(url, key):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"X-Api-Key": env[key]}), timeout=60) as res:
        return json.loads(res.read())


def seerr_requests():
    return api(f"http://127.0.0.1:{seerr_port}/api/v1/request?take=50&sort=added", "CORNER_DOWNLOADS__SEERR_API_KEY")["results"]


def sonarr(path):
    return api(f"http://127.0.0.1:{sonarr_port}/api/v3/{path}", "CORNER_SERIES__API_KEY")


def check(message, test):
    global failed
    try:
        ok = bool(test())
    except (OSError, ValueError, KeyError, StopIteration, TypeError) as err:
        ok, message = False, f"{message} ({type(err).__name__}: {err})"
    print(("ok:   " if ok else "FAIL: ") + message)
    failed |= not ok


def person(user, password):
    """Signed in to the hub as this person: call(path, form or None) -> (final URL, page)."""
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def call(path, data=None, kind="application/x-www-form-urlencoded"):
        with opener.open(urllib.request.Request(hub + path, data=data, headers={"Origin": hub, "Content-Type": kind}), timeout=90) as res:
            return res.geturl(), res.read().decode()

    call("/api/auth/login", json.dumps({"username": user, "password": password}).encode(), "application/json")
    return lambda path, form=None: call(path, None if form is None else urllib.parse.urlencode(form).encode())


profiles = {p["name"]: p["id"] for p in sonarr("qualityprofile")}
admin, kid = person("ci", "ci-pass"), person("ci-kid", "ci-kid-pass")

check("the hub offers an audio choice on a new anime", lambda: 'data-testid="audio-choice"' in kid(f"/details/tv/{VENDING}")[1])


def kids_choice():
    url, _ = kid("/api/request", {"type": "tv", "id": VENDING, "season": 1, "audio": "japanese", "back": f"/details/tv/{VENDING}"})
    made = next(r for r in seerr_requests() if r["media"]["tmdbId"] == VENDING)
    return url.endswith("req=waiting") and made["status"] == 1 and made["requestedBy"]["jellyfinUsername"] == "ci-kid" \
        and made["profileId"] == profiles["Anime - Japanese"]


check("ci-kid (not an admin) asks for the original: it waits, with that profile", kids_choice)


def admin_changes():
    url, page = admin("/api/audio", {"id": FRIEREN, "audio": "japanese"})
    show = next(s for s in sonarr("series") if s["tmdbId"] == FRIEREN)
    return url.endswith("req=audio-changed") and 'data-audio="japanese"' in page and show["qualityProfileId"] == profiles["Anime - Japanese"] \
        and show["path"].startswith("/data/media/anime/") and show["monitored"] and show["tags"]


check("ci (admin) changes Frieren to the original in Sonarr; its folder and tag stay", admin_changes)


def kid_refused():
    try:
        kid("/api/audio", {"id": FRIEREN, "audio": "dub"})
    except urllib.error.HTTPError as err:
        return err.code == 403
    return False


check("ci-kid can't change a show's audio", kid_refused)
sys.exit(1 if failed else 0)
