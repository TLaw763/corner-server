"""Example plugin server (D-019, T-015): Python standard library only.

The hub forwards /m/example-plugin/<path> here as /<path>, and
/api/m/example-plugin/<path> as /api/<path>. Pages use relative links, so
they work under any prefix.

    GET /panel            the panel the hub shows in a frame
    GET /api/ping         {"ok": true}

Test paths, so CI can check what the hub's proxy does (remove in a real plugin):

    GET  /api/headers     the request headers this server got, and tries to set
                          a cookie (the hub must forward neither its cookies nor this)
    POST /api/echo        the size of the request body it got
    GET  /go              a redirect to its own address (the hub rewrites it)
"""
import html
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

GREETING = os.environ.get("GREETING", "Hello")
SITE_NAME = os.environ.get("SITE_NAME", "")

PANEL = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<link rel="stylesheet" href="/api/theme.css">
<style>
  body {{ margin: 0; padding: 0.75rem; font-family: var(--corner-font, system-ui, sans-serif);
         background: var(--corner-bg, transparent); color: var(--corner-fg, inherit); }}
  button {{ border-radius: var(--corner-radius, 6px); border: 1px solid var(--corner-accent, #888);
           background: none; color: inherit; padding: 0.3rem 0.8rem; cursor: pointer; }}
</style>
</head>
<body>
<p data-testid="greeting">{greeting}</p>
<p><button id="ping" type="button">Ping the plugin API</button> <span id="result"></span></p>
<script>
  document.getElementById("ping").addEventListener("click", async () => {{
    const out = document.getElementById("result");
    try {{
      const res = await fetch("api/ping");
      out.textContent = res.ok ? "ok" : "failed (" + res.status + ")";
    }} catch (e) {{ out.textContent = "failed"; }}
  }});
  // Tell the hub how tall this panel is, so its frame fits.
  const report = () => parent.postMessage({{ type: "corner:resize", height: document.documentElement.scrollHeight }}, "*");
  new ResizeObserver(report).observe(document.body);
  report();
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    server_version = "example-plugin/0.1"

    def _send(self, status, body, content_type, extra=()):
        data = body.encode("utf-8")
        self.send_response(status)
        for key, value in extra:
            self.send_header(key, value)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/", "/panel"):
            self._send(200, PANEL.format(greeting=html.escape(GREETING)), "text/html; charset=utf-8")
        elif path == "/api/ping":
            self._send(200, json.dumps({"ok": True, "site": SITE_NAME}), "application/json")
        elif path == "/api/headers":
            self._send(200, json.dumps({k.lower(): v for k, v in self.headers.items()}), "application/json",
                       [("Set-Cookie", "plugin=1; Path=/")])
        elif path == "/go":
            host = self.headers.get("Host", "localhost")
            self._send(302, "", "text/plain", [("Location", f"http://{host}/panel?from=go")])
        else:
            self._send(404, json.dumps({"error": "not_found"}), "application/json")

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if path != "/api/echo":
            self._send(404, json.dumps({"error": "not_found"}), "application/json")
            return
        length = int(self.headers.get("Content-Length") or 0)
        if self.headers.get("Transfer-Encoding", "").lower() == "chunked":
            body = b""
            while True:
                size = int(self.rfile.readline().strip() or b"0", 16)
                if size == 0:
                    self.rfile.readline()
                    break
                body += self.rfile.read(size)
                self.rfile.readline()
        else:
            body = self.rfile.read(length)
        self._send(200, json.dumps({"length": len(body)}), "application/json")

    def log_message(self, fmt, *args):
        print(f"{self.address_string()} {fmt % args}", flush=True)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()
