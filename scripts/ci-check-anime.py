"""What the anime module's setup steps, and the downloads module's for it,
should have left behind (T-026), read through Sonarr's, Jellyfin's and Seerr's
APIs; then one anime asked for. Called by ci-core-up.sh, where the site says
audio = "dub". Prints ok:/FAIL: lines like it, exits 1 on any failure.

    python3 -I scripts/ci-check-anime.py ENV_FILE SONARR_PORT JELLYFIN_PORT SEERR_PORT

The request needs TMDB (internet); nothing downloads (no real indexers in CI).
Keys are read from the install's .env and never printed."""
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

env_file = sys.argv[1]
sonarr_port, jellyfin_port, seerr_port = (int(p) for p in sys.argv[2:5])
env = {}
for line in open(env_file, encoding="utf-8"):
    name, sep, value = line.strip().partition("=")
    if sep:
        env[name] = value.strip("'")
failed = False
ROOT, FRIEREN = "/data/media/anime", 209867   # TMDB id
DUB, DUAL, FOREIGN = "Audio: English Dub", "Audio: Dual/Multi", "Audio: Foreign only"
SUBS = "Subs: Foreign only"
OURS = ("Audio: ", "Subs: ")


def call(url, headers, method="GET", body=None):
    req = urllib.request.Request(url, method=method, headers=headers,
                                 data=None if body is None else json.dumps(body).encode())
    if body is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=60) as res:
        raw = res.read()
    return json.loads(raw) if raw.strip() else None


def sonarr(path, method="GET", body=None):
    return call(f"http://127.0.0.1:{sonarr_port}/api/v3/{path}", {"X-Api-Key": env["CORNER_SERIES__API_KEY"]}, method, body)


def seerr(path, method="GET", body=None):
    return call(f"http://127.0.0.1:{seerr_port}/api/v1/{path}", {"X-Api-Key": env["CORNER_DOWNLOADS__SEERR_API_KEY"]}, method, body)


def check(message, test):
    global failed
    try:
        ok = bool(test())
    except (urllib.error.URLError, OSError, ValueError, KeyError, StopIteration, TypeError) as err:
        detail = err.read(300).decode("utf-8", "replace") if isinstance(err, urllib.error.HTTPError) else ""
        ok, message = False, f"{message} ({type(err).__name__}: {err} {detail})"
    print(("ok:   " if ok else "FAIL: ") + message)
    failed |= not ok


tag = next((t["id"] for t in sonarr("tag") if t["label"] == "anime"), None)
profiles = {p["name"]: p for p in sonarr("qualityprofile")}
check("Sonarr: anime folder and tag", lambda: tag and any(r["path"].rstrip("/") == ROOT for r in sonarr("rootfolder")))
for name, minimum in (("Anime - English Dub", 1000), ("Anime - Japanese", 0), ("Anime - Dual Audio", 1000)):
    check(f"Sonarr: profile {name}, minimum score {minimum}", lambda name=name, minimum=minimum: profiles[name]["minFormatScore"] == minimum)
check("Sonarr: HD-1080p itself still takes any audio",
      lambda: all(i["score"] == 0 for i in profiles["HD-1080p"]["formatItems"] if i["name"].startswith(OURS)))
for name in ("Anime - English Dub", "Anime - Japanese", "Anime - Dual Audio"):
    check(f"Sonarr: profile {name} refuses foreign subtitles (T-063)",
          lambda name=name: next(i["score"] for i in profiles[name]["formatItems"] if i["name"] == SUBS) == -10000)

# Sonarr's own reading of release names (its regex engine, not Python's).
for title, want in (("[SubsPlease] Sousou no Frieren - 09 (1080p) [A1B2C3D4].mkv", set()),
                    ("[Yameii] Frieren - S01E09 [English Dub] [CR WEB-DL 1080p H264 AAC] [A1B2C3D4]", {DUB}),
                    ("Frieren.S01E09.1080p.CR.WEB-DL.DUAL.AAC2.0.H.264-VARYG", {DUAL}),
                    ("Frieren S01E09 Hindi Dubbed 1080p WEB-DL", {FOREIGN}),
                    ("[Tsundere-Raws] Frieren S01E09 VOSTFR 1080p WEB x264 AAC", {FOREIGN}),
                    ("[Aegi] Frieren - S01E09 [Sub Ita][BD](1080p)[AVC 10bit AAC]", {SUBS}),
                    ("[WF] Frieren - S01E09 [WEB-DL CR 1080p x264 AAC][PT-BR]", {SUBS}),
                    ("[VARYG] Frieren S01E09 1080p CR WEB-DL (Multi-Subs) [PT-BR]", set())):
    check(f"Sonarr reads {title[:44]}… as {', '.join(want) or 'Japanese'}",
          lambda title=title, want=want: {f["name"] for f in sonarr("parse?" + urllib.parse.urlencode({"title": title}))["customFormats"]
                                          if f["name"].startswith(OURS)} == want)


def clients():
    out = {}
    for c in sonarr("downloadclient"):
        fields = {f["name"]: f.get("value") for f in c["fields"]}
        sonarr("downloadclient/test", "POST", c)   # raises on a failed test
        out[fields.get("tvCategory")] = c["tags"]
    return out


check("Sonarr: qBittorrent category anime for the anime tag, tv for the rest", lambda: clients() == {"tv": [], "anime": [tag]})

folders = call(f"http://127.0.0.1:{jellyfin_port}/Library/VirtualFolders",
               {"Authorization": f'MediaBrowser Token="{env["CORNER_CORE__JELLYFIN_API_KEY"]}"'})
anime = next((f for f in folders if f["Name"] == "Anime"), {})
check("Jellyfin: Anime library (tvshows) on the anime folder",
      lambda: anime["Locations"] == [ROOT] and anime["CollectionType"] == "tvshows")
check("Jellyfin: … which looks up posters and names, and watches the folder",
      lambda: anime["LibraryOptions"]["EnableInternetProviders"] and anime["LibraryOptions"]["EnableRealtimeMonitor"])

server = next(s for s in seerr("settings/sonarr") if s["hostname"] == "sonarr")
check("Seerr: anime goes to its folder with its tag and the English dub profile; other shows as before",
      lambda: (server["activeAnimeDirectory"], server["activeAnimeProfileName"], server["animeTags"],
               server["activeDirectory"], server["activeProfileName"])
      == (ROOT, "Anime - English Dub", [tag], "/data/media/tv", "HD-1080p"))
check("Seerr uses the Anime library", lambda: any(lib["name"] == "Anime" and lib["enabled"] for lib in seerr("settings/jellyfin/library")))


def asked_for():
    seerr("request", "POST", {"mediaType": "tv", "mediaId": FRIEREN, "seasons": [1]})
    for _ in range(30):
        found = next((s for s in sonarr("series") if s["tmdbId"] == FRIEREN), None)
        if found:
            return found["path"].startswith(ROOT + "/") and found["seriesType"] == "anime" and tag in found["tags"] \
                and found["qualityProfileId"] == profiles["Anime - English Dub"]["id"]
        time.sleep(2)
    return False


check("an anime asked for lands in the anime folder: type anime, tagged, English dub profile", asked_for)
sys.exit(1 if failed else 0)
