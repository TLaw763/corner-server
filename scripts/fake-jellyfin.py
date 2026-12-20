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
                "ProviderIds": {"Tmdb": "95396"}, "ImageTags": {"Primary": "t1"}}],
    "Movie": [{"Id": "fedcba9876543210fedcba9876543210", "Name": "Home video", "ProductionYear": 2019}],
}
SEVERANCE = {"title": "Severance", "year": 2022, "tmdbId": 95396, "network": "Apple TV", "runtime": 49,
             "status": "continuing", "overview": "Mark leads a team of office workers.", "genres": ["Drama"],
             "seasons": [{"seasonNumber": 0}, {"seasonNumber": 1}, {"seasonNumber": 2}],
             "remotePoster": "https://artworks.thetvdb.com/banners/v4/series/371980/posters/a.jpg"}
PLURIBUS = {"title": "Pluribus", "year": 2025, "tmdbId": 225171, "network": "Apple TV", "seasons": [{"seasonNumber": 1}]}
DUNE = {"title": "Dune", "year": 2021, "tmdbId": 438631, "studio": "Legendary Pictures", "runtime": 155,
        "status": "released", "overview": "Paul Atreides goes to Arrakis.",
        "images": [{"coverType": "poster", "remoteUrl": "https://image.tmdb.org/t/p/original/d5.jpg"}]}
# A 1x1 PNG.
PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d4944415478da63f8cf00000301010018dd8db00000000049454e44ae426082")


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
        if path == "/Items" or path.startswith("/Items/"):
            if token_of(self) != JF_KEY:
                return self.send(401, None)
            if path == "/Items":
                if not arg("userId"):
                    return self.send(400, {})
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
                return self.send(200, [s for s in (SEVERANCE, PLURIBUS) if term and term in s["title"].lower()])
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

    def do_GET(self):
        token = token_of(self)
        url = urlparse(self.path)
        if url.path.startswith(("/Items", "/api/v3/")):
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

    def log_message(self, *args):
        pass


ThreadingHTTPServer(("127.0.0.1", int(os.environ.get("PORT", "18196"))), Handler).serve_forever()
