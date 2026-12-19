#!/usr/bin/env python3
"""A stand-in for Jellyfin's sign-in API, for the hub's CI checks (T-022).

Answers only what the hub calls: /System/Info/Public, /Users/AuthenticateByName
and /Sessions/Logout. Users: ci / ci-pass (admin), viewer / viewer-pass.
FAKE_JF_WIZARD=0 says the setup wizard isn't done. Never used on an install.

    PORT=18196 python3 -I scripts/fake-jellyfin.py
"""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

USERS = {"ci": ("ci-pass", "id-ci", True), "viewer": ("viewer-pass", "id-viewer", False)}


class Handler(BaseHTTPRequestHandler):
    def send(self, status, body=None):
        data = b"" if body is None else json.dumps(body).encode()
        self.send_response(status)
        if body is not None:
            self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/System/Info/Public":
            self.send(200, {"ServerName": "fake", "StartupWizardCompleted": os.environ.get("FAKE_JF_WIZARD", "1") == "1"})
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
            return self.send(200, {"User": {"Id": user[1], "Name": name, "Policy": {"IsAdministrator": user[2]}}, "AccessToken": "fake-token"})
        if self.path == "/Sessions/Logout":
            return self.send(204, None)
        self.send(404, {})

    def log_message(self, *args):
        pass


ThreadingHTTPServer(("127.0.0.1", int(os.environ.get("PORT", "18196"))), Handler).serve_forever()
