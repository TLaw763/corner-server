#!/usr/bin/env python3
"""A stand-in for Jellyfin's sign-in API, for the hub's CI checks (T-022).

Answers only what the hub and corner call: /System/Info/Public,
/Users/AuthenticateByName, /Sessions/Logout, and for API keys (D-024)
/Auth/Keys (admin token) and /System/Info (any valid key or token).
Users: ci / ci-pass (admin), viewer / viewer-pass.
FAKE_JF_WIZARD=0 says the setup wizard isn't done. Never used on an install.

For the series and movies panels (T-024) it also stands in for the hub's
library and picture calls (/Items, /Items/<id>/Images/<type>, key
fake-jf-key) and for Sonarr's and Radarr's lookups (/api/v3/..., keys
fake-sonarr-key and fake-radarr-key), so one fake serves all three
(JELLYFIN_URL, SONARR_URL and RADARR_URL all point at it).

For requests and downloads (T-025) it stands in for Seerr too (/api/v1/...,
key fake-seerr-key, SEERR_URL): ci is Seerr user 1 (admin), viewer is
imported on their first request. An admin's request is approved at once,
anyone else's waits (D-030). Sonarr's and Radarr's /api/v3/queue and
/api/v3/history answer by key: Pluribus is downloading, Severance S01E01 came
in on 2026-12-19.

For the download apps' sign-in (T-046): Sonarr's, Radarr's and Prowlarr's
/api/v3|v1/config/host by key, refusing what the real ones refuse, and
qBittorrent's /api/v2 (admin / fake-qbit-pass).

    PORT=18196 python3 -I scripts/fake-jellyfin.py
"""
import json
import os
from urllib.parse import parse_qs, urlparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

USERS = {"ci": ("ci-pass", "id-ci", True), "viewer": ("viewer-pass", "id-viewer", False)}
TOKENS = {}   # sign-in token -> is admin
KEYS = []     # {"AccessToken", "AppName", "DateCreated"}

# Media for the hub's panels (T-024).
JF_KEY, SONARR_KEY, RADARR_KEY = "fake-jf-key", "fake-sonarr-key", "fake-radarr-key"
SEVERANCE_ID = "0123456789abcdef0123456789abcdef"
ITEMS = {
    "Series": [{"Id": SEVERANCE_ID, "Name": "Severance", "ProductionYear": 2022,
                "ProviderIds": {"Tmdb": "95396"}, "ImageTags": {"Primary": "t1"}, "Path": "/data/media/tv/Severance"},
               # In the anime folder (T-026): under Anime when that module is on.
               {"Id": "33333333333333333333333333333333", "Name": "Frieren", "ProductionYear": 2023,
                "ProviderIds": {"Tmdb": "209867"}, "Path": "/data/media/anime/Frieren"}],
    "Movie": [{"Id": "fedcba9876543210fedcba9876543210", "Name": "Home video", "ProductionYear": 2019}],
}
# Home (T-035): ci is halfway through Severance S1E1, S1E2 is next; the
# viewer has watched nothing. Latest is an array, as in Jellyfin 10.11.
EPISODE_1 = {"Id": "11111111111111111111111111111111", "Name": "Good News About Hell", "Type": "Episode",
             "SeriesId": SEVERANCE_ID, "SeriesName": "Severance", "SeriesPrimaryImageTag": "t1",
             "ParentIndexNumber": 1, "IndexNumber": 1, "UserData": {"PlayedPercentage": 30.2}}
EPISODE_2 = {"Id": "22222222222222222222222222222222", "Name": "Half Loop", "Type": "Episode",
             "SeriesId": SEVERANCE_ID, "SeriesName": "Severance", "SeriesPrimaryImageTag": "t1",
             "ParentIndexNumber": 1, "IndexNumber": 2, "UserData": {}}
HOME = {"/UserItems/Resume": {"id-ci": [EPISODE_1]},
        "/Shows/NextUp": {"id-ci": [EPISODE_2]}}
SEVERANCE = {"title": "Severance", "year": 2022, "tmdbId": 95396, "network": "Apple TV", "runtime": 49,
             "status": "continuing", "overview": "Mark leads a team of office workers.", "genres": ["Drama"],
             "seasons": [{"seasonNumber": 0}, {"seasonNumber": 1}, {"seasonNumber": 2}],
             "remotePoster": "https://artworks.thetvdb.com/banners/v4/series/371980/posters/a.jpg"}
PLURIBUS = {"title": "Pluribus", "year": 2025, "tmdbId": 225171, "network": "Apple TV", "seasons": [{"seasonNumber": 1}]}
FRIEREN = {"title": "Frieren", "year": 2023, "tmdbId": 209867, "genres": ["Animation", "Anime"], "seasons": [{"seasonNumber": 1}]}
VENDING = {"title": "Reborn as a Vending Machine, I Now Wander the Dungeon", "year": 2023, "tmdbId": 207564, "genres": ["Anime"], "seasons": [{"seasonNumber": 1}, {"seasonNumber": 2}]}
# Shows Sonarr has no TMDB id for (T-058): Seerr knows the first by its TheTVDB id, not the second.
REBORN = {"title": "Katekyo Hitman Reborn!", "year": 2006, "tvdbId": 80975, "tmdbId": 0, "genres": ["Animation", "Anime"],
          "seasons": [{"seasonNumber": 0}, {"seasonNumber": 1}, {"seasonNumber": 2}]}
DIGIMON = {"title": "Digimon Adventure 02", "year": 2000, "tvdbId": 459436, "tmdbId": 0, "genres": ["Animation", "Anime"], "seasons": [{"seasonNumber": 1}]}
SEERR_TVDB = {80975: 45857}   # TheTVDB id -> TMDB id
# Sonarr's own list and profiles (T-039): Frieren is there, on the English dub.
PROFILES = [{"id": 4, "name": "HD-1080p"}, {"id": 7, "name": "Anime - English Dub"}, {"id": 8, "name": "Anime - Japanese"},
            {"id": 9, "name": "Anime - Dual Audio"}]
SONARR_SERIES = [{"id": 2, "tmdbId": 209867, "qualityProfileId": 7, "path": "/data/media/anime/Frieren", "title": "Frieren"},
                 {"id": 3, "tmdbId": 225171, "qualityProfileId": 4, "path": "/data/media/tv/Pluribus", "title": "Pluribus"}]
SEARCHED = []   # series ids Sonarr was told to search
DUNE = {"title": "Dune", "year": 2021, "tmdbId": 438631, "studio": "Legendary Pictures", "runtime": 155,
        "status": "released", "overview": "Paul Atreides goes to Arrakis.",
        "images": [{"coverType": "poster", "remoteUrl": "https://image.tmdb.org/t/p/original/d5.jpg"}]}
# Seerr and the queues (T-025). Media status: 2 pending, 3 processing, 4 partly, 5 available.
SEERR_KEY = "fake-seerr-key"
REQUESTS = []   # made through POST /api/v1/request, newest last (Home's "Your requests", T-035)
TITLES = {45857: "REBORN!", 95396: "Severance", 225171: "Pluribus", 438631: "Dune"}
SEERR_USERS = [{"id": 1, "jellyfinUserId": "id-ci", "permissions": 2}]
SEERR_MEDIA = {
    ("tv", 95396): {"status": 4, "seasons": [{"seasonNumber": 1, "status": 5}], "requests": []},
    ("tv", 225171): {"status": 3, "seasons": [{"seasonNumber": 1, "status": 3}], "requests": []},
}
SEERR_TV_SEASONS = {95396: [{"seasonNumber": 0, "name": "Specials", "episodeCount": 2},
                            {"seasonNumber": 1, "name": "Season 1", "episodeCount": 9},
                            {"seasonNumber": 2, "name": "Season 2", "episodeCount": 10}],
                    225171: [{"seasonNumber": 1, "name": "Season 1", "episodeCount": 9}]}
SEERR_TV_SEASONS[207564] = [{"seasonNumber": 1, "name": "Season 1", "episodeCount": 24}, {"seasonNumber": 2, "name": "Season 2", "episodeCount": 12}]
SEERR_TV_SEASONS[209867] = [{"seasonNumber": 1, "name": "Season 1", "episodeCount": 28}]
SEERR_TV_SEASONS[45857] = [{"seasonNumber": 1, "name": "Daily Life & Kokuyo Arc", "episodeCount": 33}, {"seasonNumber": 2, "name": "Varia Arc", "episodeCount": 32}]
SEERR_ANIME = {45857, 207564, 209867}   # TMDB's anime keyword
SEERR_MOVIES = {438631}
SONARR_QUEUE = [{"id": 11, "series": {"title": "Pluribus", "tmdbId": 225171},
                 "episode": {"seasonNumber": 1, "episodeNumber": 3, "title": "Grenade"},
                 "size": 1000, "sizeleft": 600, "timeleft": "00:12:00", "status": "downloading",
                 "trackedDownloadState": "downloading", "trackedDownloadStatus": "ok"},
                {"id": 12, "series": {"title": "Severance", "tmdbId": 95396},
                 "episode": {"seasonNumber": 2, "episodeNumber": 4, "title": "Woe's Hollow"},
                 "size": 1000, "sizeleft": 0, "status": "completed", "trackedDownloadState": "importPending", "trackedDownloadStatus": "warning",
                 "statusMessages": [{"title": "x.mkv", "messages": ["Episode 1x04 was not found in the grabbed release"]}]},
                # As brook had them (T-059): a copy Sonarr didn't need, and a torrent nobody shares.
                {"id": 13, "series": {"title": "Severance", "tmdbId": 95396},
                 "episode": {"seasonNumber": 2, "episodeNumber": 5, "title": "Trojan's Horse"},
                 "size": 1000, "sizeleft": 0, "status": "completed", "trackedDownloadState": "importPending", "trackedDownloadStatus": "warning",
                 "statusMessages": [{"title": "y.mkv", "messages": ["Not an upgrade for existing episode file(s). Existing quality: WEBDL-1080p. New Quality HDTV-1080p."]}]},
                {"id": 14, "series": {"title": "Pluribus", "tmdbId": 225171},
                 "episode": {"seasonNumber": 1, "episodeNumber": 6, "title": "HDP"},
                 "size": 1000, "sizeleft": 990, "status": "warning", "trackedDownloadState": "downloading", "trackedDownloadStatus": "ok",
                 "errorMessage": "The download is stalled with no connections"}]
SONARR_HISTORY = [{"id": 21, "series": {"title": "Severance", "tmdbId": 95396},
                   "episode": {"seasonNumber": 1, "episodeNumber": 1, "title": "Good News About Hell"},
                   "date": "2026-12-19T18:00:00Z", "eventType": "downloadFolderImported"}]

# A 1x1 PNG.
PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d4944415478da63f8cf00000301010018dd8db00000000049454e44ae426082")


# What /api/v*/config/host says, by API key (T-046); like the real ones, "*" can't be saved.
HOSTS = {key: {"id": 1, "authenticationMethod": "forms", "authenticationRequired": "disabledForLocalAddresses", "allowedHosts": "*",
               "username": "", "password": "", "passwordConfirmation": "", "instanceName": name}
         for key, name in (("fake-sonarr-key", "Sonarr"), ("fake-radarr-key", "Radarr"), ("fake-prowlarr-key", "Prowlarr"))}
QBIT = {"bypass_auth_subnet_whitelist_enabled": True, "save_path": "/data"}


def token_of(handler):
    header = handler.headers.get("Authorization", "")
    for part in header.split(","):
        part = part.strip()
        if part.startswith("Token=") or part.startswith('MediaBrowser Token='):
            return part.split("=", 1)[1].strip('"')
    return None


class Handler(BaseHTTPRequestHandler):
    def send(self, status, body=None):
        data = b"" if body is None else json.dumps(body).encode()
        self.send_response(status)
        if body is not None:
            self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_bytes(self, status, data, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def media(self, path, query):
        """The T-024 calls; None when the path isn't one of them."""
        arg = lambda name: (query.get(name) or [""])[0]
        if path in HOME or path == "/Items/Latest":
            if token_of(self) != JF_KEY:
                return self.send(401, None)
            if not arg("userId"):
                return self.send(400, {})
            if path == "/Items/Latest":
                if arg("userId") != "id-ci":
                    return self.send(200, [])
                wanted = arg("includeItemTypes").split(",")
                latest = ([ITEMS["Series"][0] | {"Type": "Series"}] if "Episode" in wanted else []) + \
                         ([ITEMS["Movie"][0] | {"Type": "Movie"}] if "Movie" in wanted else [])
                return self.send(200, latest)
            items = HOME[path].get(arg("userId"), [])
            return self.send(200, {"Items": items, "TotalRecordCount": len(items)})
        if path == "/Items" or path.startswith("/Items/"):
            if token_of(self) != JF_KEY:
                return self.send(401, None)
            if path == "/Items":
                if not arg("userId"):
                    return self.send(400, {})
                if arg("ids"):
                    ids = arg("ids").split(",")
                    items = [i for group in ITEMS.values() for i in group if i["Id"] in ids]
                    return self.send(200, {"Items": items, "TotalRecordCount": len(items)})
                items = [i for t in arg("IncludeItemTypes").split(",") for i in ITEMS.get(t, [])]
                return self.send(200, {"Items": items, "TotalRecordCount": len(items)})
            parts = path.split("/")
            if len(parts) == 5 and parts[3] == "Images" and parts[2] == SEVERANCE_ID:
                return self.send_bytes(200, PNG, "image/png")
            return self.send(404, {})
        if path.startswith("/api/v3/series/"):
            if self.headers.get("X-Api-Key") != SONARR_KEY:
                return self.send(401, None)
            term = arg("term").lower()
            if path == "/api/v3/series/lookup":
                if term == "tmdb:95396":
                    return self.send(200, [SEVERANCE])
                if term == "tmdb:225171":
                    return self.send(200, [PLURIBUS])
                if term == "tmdb:209867":
                    return self.send(200, [FRIEREN])
                if term == "tmdb:207564":
                    return self.send(200, [VENDING])
                if term.startswith("tvdb:"):
                    return self.send(200, [s for s in (REBORN, DIGIMON) if term == f"tvdb:{s['tvdbId']}"])
                return self.send(200, [s for s in (SEVERANCE, PLURIBUS, FRIEREN, REBORN, DIGIMON) if term and term in s["title"].lower()])
            return self.send(404, {})
        if path.startswith("/api/v3/movie/"):
            if self.headers.get("X-Api-Key") != RADARR_KEY:
                return self.send(401, None)
            if path == "/api/v3/movie/lookup":
                return self.send(200, [DUNE] if arg("term").lower() in "dune" and arg("term") else [])
            if path == "/api/v3/movie/lookup/tmdb":
                return self.send(200, DUNE) if arg("tmdbId") == "438631" else self.send(404, {})
            return self.send(404, {})
        return None

    def seerr(self, method, path, body):
        """Seerr's API as the hub calls it (T-025)."""
        if self.headers.get("X-Api-Key") != SEERR_KEY:
            return self.send(401, {"message": "Unauthorized"})
        as_user = next((u for u in SEERR_USERS if str(u["id"]) == self.headers.get("X-Api-User", "1")), None)
        if method == "GET" and path == "/api/v1/user":
            return self.send(200, {"results": SEERR_USERS})
        if method == "POST" and path == "/api/v1/user/import-from-jellyfin":
            made = []
            for jid in body.get("jellyfinUserIds", []):
                if any(u["jellyfinUserId"] == jid for u in SEERR_USERS):
                    continue
                user = {"id": len(SEERR_USERS) + 1, "jellyfinUserId": jid, "permissions": 32}
                SEERR_USERS.append(user)
                made.append(user)
            return self.send(201, made)
        if method == "POST" and path.startswith("/api/v1/user/") and path.endswith("/settings/permissions"):
            user = next((u for u in SEERR_USERS if f"/user/{u['id']}/" in path), None)
            if not user:
                return self.send(404, {})
            user["permissions"] = body.get("permissions", 0)
            return self.send(200, {"permissions": user["permissions"]})
        if method == "POST" and path == "/api/v1/request":
            if not as_user:
                return self.send(403, {"message": "No such user"})
            key = (body.get("mediaType"), body.get("mediaId"))
            known = key[0] == "movie" and key[1] in SEERR_MOVIES or key[0] == "tv" and key[1] in SEERR_TV_SEASONS
            if not known:
                return self.send(404, {"message": "Unknown media"})
            media = SEERR_MEDIA.setdefault(key, {"status": 1, "seasons": [], "requests": []})
            if key[0] == "movie" and media["status"] > 1:
                return self.send(409, {"message": "Request for this media already exists."})
            approved = as_user["permissions"] & 2 == 2
            status = 2 if approved else 1
            seasons = body.get("seasons") or []
            if key[0] == "tv":
                if seasons == "all":
                    seasons = [s["seasonNumber"] for s in SEERR_TV_SEASONS[key[1]] if s["seasonNumber"] > 0]
                media["requests"].append({"status": status, "seasons": [{"seasonNumber": n} for n in seasons]})
            if media["status"] < 3:
                media["status"] = 3 if approved else 2
            # As Seerr v3.5.2: a profile from anyone but an admin is dropped.
            made = {"id": len(REQUESTS) + 1, "status": status, "profileId": body.get("profileId") if approved else None, "requestedBy": {"id": as_user["id"]},
                    "media": {"tmdbId": key[1], "mediaType": key[0], "status": media["status"]},
                    "seasons": [{"seasonNumber": n} for n in seasons] if key[0] == "tv" else []}
            REQUESTS.append(made)
            return self.send(201, {k: made[k] for k in ("id", "status", "profileId", "seasons")})
        if method == "PUT" and path.startswith("/api/v1/request/"):
            made = next((r for r in REQUESTS if path == f"/api/v1/request/{r['id']}"), None)
            if not made or as_user["permissions"] & 2 != 2:
                return self.send(404 if not made else 403, {})
            if made["status"] != 1:
                return self.send(409, {"message": "Only pending requests can be modified."})
            made["profileId"] = body.get("profileId")
            return self.send(200, made)
        if method == "GET" and path == "/api/v1/request":
            query = parse_qs(urlparse(self.path).query)
            by = (query.get("requestedBy") or [""])[0]
            mine = [r for r in reversed(REQUESTS) if not by or str(r["requestedBy"]["id"]) == by]
            take = int((query.get("take") or ["20"])[0])
            return self.send(200, {"pageInfo": {"results": len(mine)}, "results": mine[:take]})
        if method == "GET" and path == "/api/v1/media":
            results = [{"tmdbId": k[1], "mediaType": k[0], "status": m["status"]} for k, m in SEERR_MEDIA.items()]
            return self.send(200, {"pageInfo": {"results": len(results)}, "results": results})
        if method == "GET" and path == "/api/v1/search":
            by, _, given = (parse_qs(urlparse(self.path).query).get("query") or [""])[0].partition(":")
            tmdb = SEERR_TVDB.get(int(given)) if by == "tvdb" and given.isdigit() else None
            results = [{"id": tmdb, "mediaType": "tv", "name": TITLES[tmdb]}] if tmdb else []
            return self.send(200, {"page": 1, "totalPages": 1, "totalResults": len(results), "results": results})
        parts = path.split("/")
        if method == "GET" and len(parts) == 5 and parts[3] in ("tv", "movie") and parts[4].isdigit():
            kind, tmdb = parts[3], int(parts[4])
            if (kind == "tv" and tmdb not in SEERR_TV_SEASONS) or (kind == "movie" and tmdb not in SEERR_MOVIES):
                return self.send(404, {"message": "Unable to retrieve media."})
            out = {"id": tmdb, ("name" if kind == "tv" else "title"): TITLES.get(tmdb, f"Title {tmdb}")}
            if kind == "tv":
                out["seasons"] = SEERR_TV_SEASONS[tmdb]
                out["externalIds"] = {"tvdbId": next((tvdb for tvdb, t in SEERR_TVDB.items() if t == tmdb), None)}
                out["keywords"] = [{"id": 210024, "name": "anime"}] if tmdb in SEERR_ANIME else []
            if (kind, tmdb) in SEERR_MEDIA:
                out["mediaInfo"] = SEERR_MEDIA[(kind, tmdb)]
            return self.send(200, out)
        return self.send(404, {})

    def arr_activity(self, path):
        """Sonarr's and Radarr's queue and import history (T-025), told apart by key."""
        key = self.headers.get("X-Api-Key")
        if key not in (SONARR_KEY, RADARR_KEY):
            return self.send(401, None)
        sonarr = key == SONARR_KEY
        if path == "/api/v3/queue":
            records = SONARR_QUEUE if sonarr else []
        else:
            records = SONARR_HISTORY if sonarr else []
        return self.send(200, {"page": 1, "pageSize": 100, "totalRecords": len(records), "records": records})

    def arr_wanted(self, path):
        """What Sonarr and Radarr haven't found (T-040): two Pluribus episodes; Radarr nothing. Sonarr's indexers are all paused."""
        key = self.headers.get("X-Api-Key")
        if key not in (SONARR_KEY, RADARR_KEY):
            return self.send(401, None)
        sonarr = key == SONARR_KEY
        if path == "/api/v3/health":
            return self.send(200, [{"source": "IndexerStatusCheck", "type": "error", "message": "All indexers are unavailable due to failures"}] if sonarr else [])
        show = next(s for s in SONARR_SERIES if s.get("tmdbId") == 225171) if sonarr else None
        records = [{"id": 9000 + n, "seriesId": show["id"], "seasonNumber": 1, "episodeNumber": n} for n in (4, 5)] if sonarr else []
        return self.send(200, {"page": 1, "pageSize": 1000, "totalRecords": len(records), "records": records})

    def sign_in_host(self, body=None):
        host = HOSTS.get(self.headers.get("X-Api-Key"))
        if host is None:
            return self.send(401, None)
        if body is None:
            return self.send(200, host)
        same = body.get("password") == host["password"]
        if not body.get("username") or not body.get("password") or "*" in body.get("allowedHosts", "") \
                or not (same or body["password"] == body.get("passwordConfirmation")):
            return self.send(400, [{"errorMessage": "refused"}])
        host.update(body, allowedHosts="*", passwordConfirmation="", password=body["password"] if same else "hash:" + body["password"])
        return self.send(202, 1)

    def qbit(self, path, raw=b""):
        form = {k: v[0] for k, v in parse_qs(raw.decode()).items()}
        if path == "/api/v2/auth/login":
            if (form.get("username"), form.get("password")) != ("admin", "fake-qbit-pass"):
                return self.send(401, None)
            self.send_response(204)
            self.send_header("Set-Cookie", "SID=fake-sid; HttpOnly; path=/")
            return self.end_headers()
        if "SID=fake-sid" not in self.headers.get("Cookie", ""):
            return self.send(403, None)
        if path == "/api/v2/app/setPreferences":
            QBIT.update(json.loads(form["json"]))
        return self.send(200, QBIT if path == "/api/v2/app/preferences" else None)

    def do_GET(self):
        token = token_of(self)
        url = urlparse(self.path)
        if url.path in ("/api/v3/config/host", "/api/v1/config/host"):
            return self.sign_in_host()
        if url.path.startswith("/api/v2/"):
            return self.qbit(url.path)
        if url.path.startswith("/api/v1/"):
            return self.seerr("GET", url.path, {})
        if url.path in ("/api/v3/series", "/api/v3/qualityprofile"):
            if self.headers.get("X-Api-Key") != SONARR_KEY:
                return self.send(401, None)
            return self.send(200, SONARR_SERIES if url.path.endswith("series") else PROFILES)
        if url.path == "/test/searched":   # for the smoke test only
            return self.send(200, SEARCHED)
        if url.path in ("/api/v3/queue", "/api/v3/history"):
            return self.arr_activity(url.path)
        if url.path in ("/api/v3/wanted/missing", "/api/v3/health"):
            return self.arr_wanted(url.path)
        if url.path.startswith(("/Items", "/UserItems/", "/Shows/", "/api/v3/")):
            return self.media(url.path, parse_qs(url.query))
        if self.path == "/System/Info/Public":
            self.send(200, {"ServerName": "fake", "StartupWizardCompleted": os.environ.get("FAKE_JF_WIZARD", "1") == "1"})
        elif self.path == "/System/Info":
            ok = token in TOKENS or any(k["AccessToken"] == token for k in KEYS)
            self.send(200, {"ServerName": "fake"}) if ok else self.send(401, None)
        elif self.path == "/Auth/Keys":
            self.send(200, {"Items": KEYS, "TotalRecordCount": len(KEYS)}) if TOKENS.get(token) else self.send(403, None)
        else:
            self.send(404, {})

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        if self.path.startswith("/api/v2/"):
            return self.qbit(self.path, raw)
        if self.path.startswith("/api/v1/"):
            try:
                body = json.loads(raw or b"{}")
            except ValueError:
                return self.send(400, {})
            return self.seerr("POST", urlparse(self.path).path, body if isinstance(body, dict) else {})
        if self.path == "/api/v3/command" and self.headers.get("X-Api-Key") == SONARR_KEY:
            SEARCHED.append(json.loads(raw)["seriesId"])
            return self.send(201, {})
        if self.path == "/Users/AuthenticateByName":
            try:
                body = json.loads(raw or b"{}")
            except ValueError:
                return self.send(400, {})
            user = USERS.get(str(body.get("Username", "")).lower())
            if not user or body.get("Pw") != user[0]:
                return self.send(401, None)
            name = str(body["Username"])
            token = f"fake-token-{len(TOKENS) + 1}"
            TOKENS[token] = user[2]
            return self.send(200, {"User": {"Id": user[1], "Name": name, "Policy": {"IsAdministrator": user[2]}}, "AccessToken": token})
        if self.path == "/Sessions/Logout":
            TOKENS.pop(token_of(self), None)
            return self.send(204, None)
        if self.path.startswith("/Auth/Keys?app="):
            if not TOKENS.get(token_of(self)):
                return self.send(403, None)
            KEYS.append({"AccessToken": f"key{len(KEYS) + 1:02d}" + "0" * 27, "AppName": self.path.split("=", 1)[1],
                         "DateCreated": f"2026-12-20T00:00:{len(KEYS):02d}Z"})
            return self.send(204, None)
        self.send(404, {})

    def do_PUT(self):
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        except ValueError:
            return self.send(400, {})
        path = urlparse(self.path).path
        if path in ("/api/v3/config/host/1", "/api/v1/config/host/1"):
            return self.sign_in_host(body)
        if path.startswith("/api/v1/"):
            return self.seerr("PUT", path, body)
        if path == "/api/v3/series/editor" and self.headers.get("X-Api-Key") == SONARR_KEY:
            for s in SONARR_SERIES:
                if s["id"] in body.get("seriesIds", []):
                    s["qualityProfileId"] = body["qualityProfileId"]
            return self.send(202, SONARR_SERIES)
        return self.send(404, {})

    def log_message(self, *args):
        pass


ThreadingHTTPServer(("127.0.0.1", int(os.environ.get("PORT", "18196"))), Handler).serve_forever()
