#!/usr/bin/env bash
# Plugin proxy check (T-015 PR B, D-019): start the example plugin and the
# built standalone hub, point hub.json at the plugin, and check what the hub
# forwards, strips and adds. Needs a finished `npm -w hub run build`.
#
# The plugin runs in Docker (the official Python image, as on an install) when
# Docker is there, else with the local python3 (laptops without Docker).
# Force one with PLUGIN_RUNNER=docker or PLUGIN_RUNNER=python.
set -euo pipefail
cd "$(dirname "$0")/.."

server=hub/.next/standalone/hub/server.js
[[ -f $server ]] || { echo "no $server: run npm -w hub run build first"; exit 1; }
app=sites/examples/modules/example-plugin/app
image=public.ecr.aws/docker/library/python:3.13-alpine
runner=${PLUGIN_RUNNER:-$(command -v docker >/dev/null && echo docker || echo python)}

tmp=$(mktemp -d)
hub_pid="" plugin_pid="" container="" jf_pid=""
port=${SMOKE_PORT:-3098} plugin_port=${PLUGIN_PORT:-18080} jf_port=${SMOKE_JF_PORT:-18197}
jar=$tmp/cookies
# Plain ifs: under set -e a false `[[ … ]] &&` at the end of a function makes
# it fail, which would end the exit trap before the hub is stopped.
stop_plugin() {
  if [[ -n $container ]]; then docker rm -f "$container" >/dev/null 2>&1 || true; container=""; fi
  if [[ -n $plugin_pid ]]; then kill "$plugin_pid" 2>/dev/null || true; wait "$plugin_pid" 2>/dev/null || true; plugin_pid=""; fi
}
cleanup() {
  stop_plugin
  if [[ -n $hub_pid ]]; then kill "$hub_pid" 2>/dev/null || true; wait "$hub_pid" 2>/dev/null || true; fi
  if [[ -n $jf_pid ]]; then kill "$jf_pid" 2>/dev/null || true; fi
  rm -rf "$tmp"
}
trap cleanup EXIT
fail=0

check() {  # check <message> <command…>
  local msg=$1; shift
  if "$@"; then echo "ok:   $msg"; else echo "FAIL: $msg"; fail=1; fi
}
# Signed in as ci (T-022) through the cookie jar.
status() { curl -s -b "$jar" -o /dev/null -w '%{http_code}' "${@:2}" "http://127.0.0.1:$port$1"; }
body() { curl -s -b "$jar" "${@:2}" "http://127.0.0.1:$port$1"; }
headers() { curl -s -b "$jar" -o /dev/null -D - "${@:2}" "http://127.0.0.1:$port$1" | tr -d '\r'; }

wait_for() {  # wait_for <url> <what>
  for _ in $(seq 1 75); do
    [[ $(curl -s -o /dev/null -w '%{http_code}' "$1") =~ ^[1-5] ]] && return 0
    sleep 0.2
  done
  echo "$2 didn't start"; return 1
}

start_plugin() {
  if [[ $runner == docker ]]; then
    container=corner-ci-plugin-$$
    docker run -d --rm --name "$container" -p "127.0.0.1:$plugin_port:8080" --read-only --user 65534:65534 \
      -v "$PWD/$app:/app:ro" -e GREETING="Hi from CI" -e SITE_NAME="CI" "$image" python3 -I /app/server.py >/dev/null
  else
    GREETING="Hi from CI" SITE_NAME="CI" PORT=$plugin_port python3 -I "$app/server.py" >"$tmp/plugin.log" 2>&1 &
    plugin_pid=$!
  fi
  wait_for "http://127.0.0.1:$plugin_port/api/ping" "plugin ($runner)" || { [[ -n $container ]] && docker logs "$container"; cat "$tmp/plugin.log" 2>/dev/null; exit 1; }
}

# A server left on these ports would answer instead and fake the results.
for p in $port $plugin_port $jf_port; do
  if curl -s -o /dev/null "http://127.0.0.1:$p/"; then echo "port $p is already in use: stop what runs there first"; exit 1; fi
done

echo "== plugin runs with $runner"
start_plugin

# hub.json: the two-modules example plus the example plugin as corner render
# writes it (ci-plugin-install.sh checks that part), its url on the published port.
cli/bin/corner render --site sites/examples/two-modules/site.toml --out "$tmp/site" >/dev/null
python3 - "$tmp/site/hub/hub.json" "$tmp/hub.json" "http://127.0.0.1:$plugin_port" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
d["modules"].append({
    "id": "example-plugin", "name": "Example plugin", "version": "0.1.0", "kind": "module",
    "provides": [], "settings": {"greeting": "Hi from CI"},
    "hub": {"mode": "service", "url": sys.argv[3],
            "panels": [{"id": "main", "title": "Example plugin", "path": "/panel"}]},
})
json.dump(d, open(sys.argv[2], "w"))
PY

PORT=$jf_port python3 -I scripts/fake-jellyfin.py &
jf_pid=$!
wait_for "http://127.0.0.1:$jf_port/System/Info/Public" "fake Jellyfin"
HUB_CONFIG=$tmp/hub.json HUB_STATE=$tmp/state JELLYFIN_URL=http://127.0.0.1:$jf_port \
  PORT=$port HOSTNAME=127.0.0.1 NEXT_TELEMETRY_DISABLED=1 node "$server" >"$tmp/hub.log" 2>&1 &
hub_pid=$!
wait_for "http://127.0.0.1:$port/api/health" hub || { cat "$tmp/hub.log"; exit 1; }
signed=$(curl -s -c "$jar" -o /dev/null -w '%{http_code}' -H 'Content-Type: application/json' \
  -d '{"username":"ci","password":"ci-pass"}' "http://127.0.0.1:$port/api/auth/login")
[[ $signed == 200 ]] || { echo "sign-in as ci failed ($signed)"; cat "$tmp/hub.log"; exit 1; }

echo "== panel and pages"
home=$(body /)
check "the dock lists the built-in module and the plugin" bash -c 'grep -q "href=\"/?m=example-web\"" <<<"$1" && grep -q "href=\"/?m=example-plugin\"" <<<"$1"' _ "$home"
check "the plugin's page frames its panel, sandboxed" grep -q '<iframe[^>]*src="/m/example-plugin/panel"[^>]*sandbox="allow-scripts allow-forms allow-popups"' <<<"$(body '/?m=example-plugin')"
check "the built-in module's page shows its panel" grep -q 'data-module="example-web"' <<<"$(body '/?m=example-web')"
check "home links the theme" grep -q 'href="/api/theme.css"' <<<"$home"
check "theme.css has the tokens" grep -q -- '--corner-accent' <<<"$(body /api/theme.css)"
panel_headers=$(headers /m/example-plugin/panel)
check "/m/example-plugin/panel → 200" grep -q '^HTTP/1.1 200' <<<"$panel_headers"
check "panel shows its greeting setting" grep -q 'Hi from CI' <<<"$(body /m/example-plugin/panel)"
check "panel is served with the CSP sandbox" grep -qi '^content-security-policy: sandbox allow-scripts allow-forms allow-popups' <<<"$panel_headers"
check "panel is served with nosniff" grep -qi '^x-content-type-options: nosniff' <<<"$panel_headers"
check "/m/example-plugin → 308 to /m/example-plugin/" grep -qi '^location: /m/example-plugin/$' <<<"$(headers /m/example-plugin)"
check "trailing slash reaches the plugin (/m/example-plugin/ → its panel)" grep -q 'data-testid="greeting"' <<<"$(body /m/example-plugin/)"
check "plugin redirect to its own address is rewritten under /m/example-plugin/" grep -qi '^location: /m/example-plugin/panel?from=go$' <<<"$(headers /m/example-plugin/go)"

echo "== API"
check "GET /api/m/example-plugin/ping → 200" test "$(status /api/m/example-plugin/ping)" = 200
check "the page path reaches the API too (/m/example-plugin/api/ping)" grep -q '"ok": true' <<<"$(body /m/example-plugin/api/ping)"
echo_headers=$(body /api/m/example-plugin/headers -H 'Cookie: hub_session=secret' -H 'Authorization: Bearer secret' -H 'X-Forwarded-For: 6.6.6.6')
check "the hub's Cookie doesn't reach the plugin" bash -c '! grep -q hub_session <<<"$1"' _ "$echo_headers"
check "the hub's Authorization doesn't reach the plugin" bash -c '! grep -qi "\"authorization\"" <<<"$1"' _ "$echo_headers"
check "a client's X-Forwarded-For doesn't reach the plugin" bash -c '! grep -q 6.6.6.6 <<<"$1"' _ "$echo_headers"
check "the plugin gets its root as X-Forwarded-Prefix" grep -q '"x-forwarded-prefix": "/m/example-plugin"' <<<"$echo_headers"
check "the hub's session cookie doesn't reach the plugin" bash -c '! grep -q corner_session <<<"$1"' _ "$(body /api/m/example-plugin/headers)"
user_headers=$(body /api/m/example-plugin/headers -H 'X-Corner-User: someone-else' -H 'X-Corner-Admin: 1')
check "the plugin is told who is signed in (X-Corner-User)" grep -q '"x-corner-user": "id-ci"' <<<"$user_headers"
check "… and their name and admin flag" bash -c 'grep -q "\"x-corner-user-name\": \"ci\"" <<<"$1" && grep -q "\"x-corner-admin\": \"1\"" <<<"$1"' _ "$user_headers"
check "a client's own X-Corner-User doesn't pass" bash -c '! grep -q someone-else <<<"$1"' _ "$user_headers"
anon_headers=$(curl -s -H 'X-Corner-User: someone-else' -H 'X-Corner-Admin: 1' "http://127.0.0.1:$port/api/m/example-plugin/headers")
check "without a session: no user headers, spoofed ones dropped (plugins not gated yet, T-031)" bash -c '! grep -qi "x-corner-" <<<"$1"' _ "$anon_headers"
check "the plugin's Set-Cookie doesn't reach the browser" bash -c '! grep -qi "^set-cookie" <<<"$1"' _ "$(headers /api/m/example-plugin/headers)"
head -c 3000000 /dev/zero > "$tmp/upload"
check "POST 3 MB body is forwarded whole" grep -q '"length": 3000000' <<<"$(body /api/m/example-plugin/echo -X POST --data-binary @"$tmp/upload")"
check "POST streamed (chunked) body reaches the plugin whole, with a length" grep -q '"length": 3000000' <<<"$(body /api/m/example-plugin/echo -X POST -H 'Transfer-Encoding: chunked' --data-binary @"$tmp/upload")"
head -c 11000000 /dev/zero > "$tmp/big"
check "POST over 10 MB → 413" test "$(status /api/m/example-plugin/echo -X POST --data-binary @"$tmp/big")" = 413
check "POST over 10 MB streamed → 413" test "$(status /api/m/example-plugin/echo -X POST -H 'Transfer-Encoding: chunked' --data-binary @"$tmp/big")" = 413

echo "== CORS for the plugin's own sandboxed frames only"
own=$(headers /m/example-plugin/api/ping -H 'Origin: null' -H "Referer: http://127.0.0.1:$port/m/example-plugin/panel")
check "its own frame (Origin null, its Referer) may read the answer" grep -qi '^access-control-allow-origin: null' <<<"$own"
other=$(headers /m/example-plugin/api/ping -H 'Origin: null' -H 'Referer: http://evil.example/m/example-plugin/panel')
check "a sandboxed frame on another site may not" bash -c '! grep -qi "^access-control-allow-origin" <<<"$1"' _ "$other"
check "preflight from its own frame → 204" test "$(status /m/example-plugin/api/echo -X OPTIONS -H 'Origin: null' -H "Referer: http://127.0.0.1:$port/m/example-plugin/panel" -H 'Access-Control-Request-Method: POST')" = 204

echo "== health and modules that aren't plugins"
check "health lists the plugin as a service module" grep -q '"services":\[{"id":"example-plugin","mode":"service"}\]' <<<"$(body /api/health)"
check "/m/ for a built-in module → 404" test "$(status /m/example-web/x)" = 404
check "/m/ for an unknown module → 404" test "$(status /m/nope/x)" = 404
check "built-in API still answers" test "$(status /api/m/example-web/ping)" = 200
check "built-in API answers HEAD like GET" test "$(status /api/m/example-web/ping -I)" = 200
check "built-in API answers OPTIONS with 204" test "$(status /api/m/example-web/ping -X OPTIONS)" = 204

echo "== plugin stopped"
stop_plugin
check "its page → 502" test "$(status /m/example-plugin/panel)" = 502
check "the page explains, as HTML in the frame" grep -q 'data-testid="plugin-unavailable"' <<<"$(body /m/example-plugin/panel -H 'Accept: text/html')"
check "its API → 502 JSON" grep -q '"error":"unreachable"' <<<"$(body /api/m/example-plugin/ping)"
check "home page still loads (200)" test "$(status /)" = 200
check "health stays ok (200)" test "$(status /api/health)" = 200

exit "$fail"
