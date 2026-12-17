#!/usr/bin/env bash
# Hub smoke test (T-005, D-005 layer 1): start the built standalone hub with
# each example site's hub.json and check what it shows and answers.
# Needs a finished `npm -w hub run build`. Run from anywhere.
set -euo pipefail
cd "$(dirname "$0")/.."

server=hub/.next/standalone/hub/server.js
[[ -f $server ]] || { echo "no $server: run npm -w hub run build first"; exit 1; }

tmp=$(mktemp -d)
pid=""
cleanup() { [[ -n $pid ]] && kill "$pid" 2>/dev/null; rm -rf "$tmp"; }
trap cleanup EXIT
fail=0
port=3099

check() {  # check <message> <command…>
  local msg=$1; shift
  if "$@"; then echo "ok:   $msg"; else echo "FAIL: $msg"; fail=1; fi
}
status() { curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$port$1"; }
body() { curl -s "http://127.0.0.1:$port$1"; }

start() {  # start <hub.json path>
  [[ -n $pid ]] && { kill "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true; }
  HUB_CONFIG=$1 PORT=$port HOSTNAME=127.0.0.1 NEXT_TELEMETRY_DISABLED=1 node "$server" >"$tmp/server.log" 2>&1 &
  pid=$!
  for _ in $(seq 1 50); do
    [[ $(status /api/health) =~ ^(200|503)$ ]] && return 0
    sleep 0.2
  done
  echo "hub didn't start:"; cat "$tmp/server.log"; exit 1
}

for site in two-modules minimal; do
  cli/bin/corner render --site "sites/examples/$site/site.toml" --out "$tmp/$site" >/dev/null
done

echo "== two-modules"
start "$tmp/two-modules/hub/hub.json"
home=$(body /)
check "home shows the example-web panel with its greeting" grep -q 'Welcome \$USER<!-- --> from <!-- -->Sam&#x27;s corner \$HOME' <<<"$home"
check "home shows the site name" grep -q "<h1>Sam&#x27;s corner \$HOME</h1>" <<<"$home"
check "GET /api/m/example-web/ping → 200 with the port setting" grep -q '"port":8090' <<<"$(body /api/m/example-web/ping)"
check "route params: echo/hello → hello" grep -q '"word":"hello"' <<<"$(body /api/m/example-web/echo/hello)"
check "POST to a GET route → 405" test "$(curl -s -o /dev/null -w '%{http_code}' -X POST "http://127.0.0.1:$port/api/m/example-web/ping")" = 405
check "unknown route of an enabled module → 404" test "$(status /api/m/example-web/nope)" = 404
check "module without a hub part → 404" test "$(status /api/m/example-worker/x)" = 404
check "health lists example-web" grep -q '"modules":\["example-web"\]' <<<"$(body /api/health)"

echo "== minimal (example-web on, worker off)"
start "$tmp/minimal/hub/hub.json"
check "home shows example-web with its default greeting" grep -q 'Hello<!-- --> from <!-- -->Minimal' <<<"$(body /)"

echo "== a panel that throws"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); [m["settings"].update(greeting="fail-panel") for m in d["modules"] if m["id"]=="example-web"]; json.dump(d,open(sys.argv[2],"w"))' \
  "$tmp/two-modules/hub/hub.json" "$tmp/fail.json"
start "$tmp/fail.json"
check "page still loads (200)" test "$(status /)" = 200
check "broken panel shows a notice" grep -q 'data-testid="panel-error"' <<<"$(body /)"
check "the module's other panel still renders" grep -q 'fail-panel<!-- --> from' <<<"$(body /)"

echo "== no hub.json"
start "$tmp/missing.json"
check "home explains the missing setup" grep -q 'data-testid="setup-needed"' <<<"$(body /)"
check "health → 503" test "$(status /api/health)" = 503
check "module API → 404" test "$(status /api/m/example-web/ping)" = 404

echo "== example-web turned off"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["modules"]=[m for m in d["modules"] if m["id"]!="example-web"]; json.dump(d,open(sys.argv[2],"w"))' \
  "$tmp/two-modules/hub/hub.json" "$tmp/off.json"
start "$tmp/off.json"
check "panel hidden" bash -c '! grep -q "data-module=\"example-web\"" <<<"$1"' _ "$(body /)"
check "its API → 404" test "$(status /api/m/example-web/ping)" = 404

exit "$fail"
