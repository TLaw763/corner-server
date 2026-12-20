#!/usr/bin/env bash
# Hub smoke test (T-005, D-005 layer 1): start the built standalone hub with
# each example site's hub.json and check what it shows and answers, and the
# sign-in (T-022) against scripts/fake-jellyfin.py, and the series and movies
# panels (T-024) against the same fake standing in for Sonarr and Radarr.
# Needs a finished `npm -w hub run build`. Run from anywhere.
set -euo pipefail
cd "$(dirname "$0")/.."

server=hub/.next/standalone/hub/server.js
[[ -f $server ]] || { echo "no $server: run npm -w hub run build first"; exit 1; }

tmp=$(mktemp -d)
pid="" jf_pid=""
cleanup() {
  if [[ -n $pid ]]; then kill "$pid" 2>/dev/null || true; fi
  if [[ -n $jf_pid ]]; then kill "$jf_pid" 2>/dev/null || true; fi
  rm -rf "$tmp"
}
trap cleanup EXIT
fail=0
port=3099 jf_port=18196
jar=$tmp/cookies

check() {  # check <message> <command…>
  local msg=$1; shift
  if "$@"; then echo "ok:   $msg"; else echo "FAIL: $msg"; fail=1; fi
}
# Signed in (cookie jar) unless asked otherwise: anon_status / anon_body.
status() { curl -s -b "$jar" -o /dev/null -w '%{http_code}' "${@:2}" "http://127.0.0.1:$port$1"; }
body() { curl -s -b "$jar" "${@:2}" "http://127.0.0.1:$port$1"; }
anon_status() { curl -s -o /dev/null -w '%{http_code}' "${@:2}" "http://127.0.0.1:$port$1"; }
anon_body() { curl -s "${@:2}" "http://127.0.0.1:$port$1"; }
sign_in() {  # sign_in <user> <password> [jar]: prints the status
  curl -s -c "${3:-$jar}" -o /dev/null -w '%{http_code}' -H 'Content-Type: application/json' \
    -d "{\"username\":\"$1\",\"password\":\"$2\"}" "http://127.0.0.1:$port/api/auth/login"
}

for p in $port $jf_port; do
  if curl -s -o /dev/null "http://127.0.0.1:$p/"; then echo "port $p is already in use: stop what runs there first"; exit 1; fi
done
PORT=$jf_port python3 -I scripts/fake-jellyfin.py &
jf_pid=$!
for _ in $(seq 1 50); do
  if curl -s -o /dev/null "http://127.0.0.1:$jf_port/System/Info/Public"; then break; fi
  sleep 0.1
done

# The media keys (T-024); `keys=no start …` starts the hub without them.
start() {  # start <hub.json path>
  [[ -n $pid ]] && { kill "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true; }
  local jk=fake-jf-key sk=fake-sonarr-key rk=fake-radarr-key
  [[ ${keys:-yes} == no ]] && jk="" sk="" rk=""
  JELLYFIN_API_KEY=$jk SONARR_API_KEY=$sk RADARR_API_KEY=$rk \
    SONARR_URL=http://127.0.0.1:$jf_port RADARR_URL=http://127.0.0.1:$jf_port \
    HUB_CONFIG=$1 HUB_STATE=$tmp/state JELLYFIN_URL=http://127.0.0.1:$jf_port \
    PORT=$port HOSTNAME=127.0.0.1 NEXT_TELEMETRY_DISABLED=1 node "$server" >"$tmp/server.log" 2>&1 &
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
# series + movies (T-024): the real modules, rendered into a throwaway site.
mkdir -p "$tmp/media-site"
printf '[site]\nname = "Media test"\n\n[modules.series]\n\n[modules.movies]\n' >"$tmp/media-site/site.toml"
cli/bin/corner render --site "$tmp/media-site/site.toml" --out "$tmp/media" >/dev/null

echo "== two-modules: sign-in (T-022)"
start "$tmp/two-modules/hub/hub.json"
check "home without a session → redirect to /login" grep -qi '^location: /login' <<<"$(curl -s -o /dev/null -D - "http://127.0.0.1:$port/" | tr -d '\r')"
check "sign-in page has the form" grep -q 'data-testid="login-form"' <<<"$(anon_body /login)"
check "the page's own CSS loads (static files beside the server)" bash -c 'css=$(grep -oE "/_next/static/[^\"]+\.css" <<<"$1" | head -1); [ -n "$css" ] && [ "$(curl -s -o /dev/null -w "%{http_code}" "$2$css")" = 200 ]' _ "$(anon_body /login)" "http://127.0.0.1:$port"
check "built-in module API without a session → 401" test "$(anon_status /api/m/example-web/ping)" = 401
check "/api/auth/me without a session → 401" test "$(anon_status /api/auth/me)" = 401
check "health stays open" test "$(anon_status /api/health)" = 200
check "theme.css stays open" test "$(anon_status /api/theme.css)" = 200
check "theme.css has light, dark and the person's choice (D-023)" bash -c 'grep -q "prefers-color-scheme: dark" <<<"$1" && grep -q ":root\[data-mode=\"dark\"\]" <<<"$1" && grep -q -- "--corner-surface:" <<<"$1"' _ "$(curl -s "http://127.0.0.1:$port/api/theme.css")"
check "corner_mode=dark → <html data-mode=\"dark\">" grep -q '<html lang="en" data-mode="dark"' <<<"$(curl -s -b corner_mode=dark "http://127.0.0.1:$port/login")"
check "an unknown corner_mode is ignored (auto)" bash -c '! grep -q "data-mode=" <<<"$1"' _ "$(curl -s -b 'corner_mode="><script>' "http://127.0.0.1:$port/login")"
check "wrong password → 401" test "$(sign_in ci wrong "$tmp/nojar")" = 401
check "sign-in that isn't JSON → 415" test "$(anon_status /api/auth/login -X POST -d 'username=ci&password=ci-pass')" = 415
for _ in 1 2; do sign_in nobody wrong "$tmp/nojar" >/dev/null; done
check "3rd try in a row for one username → 429 (below Jellyfin's lockout)" test "$(sign_in nobody wrong "$tmp/nojar")" = 429
# Wait for these 20 only: a bare `wait` would also wait for the hub and fake Jellyfin.
burst=()
for _ in $(seq 1 20); do sign_in burst wrong "$tmp/nojar" >>"$tmp/burst" & burst+=($!); done
wait "${burst[@]}"
check "20 tries at once: only 2 reach Jellyfin ($(tr -d '\n' <"$tmp/burst"))" test "$(grep -o 401 "$tmp/burst" | wc -l)" = 2
check "another user isn't slowed down by it" test "$(sign_in viewer viewer-pass "$tmp/viewer")" = 200
check "right password → 200" test "$(sign_in ci ci-pass)" = 200
check "cookie is httpOnly and SameSite=Lax" grep -q '#HttpOnly_127.0.0.1' "$jar"
check "state folder has hub.db and an owner-only session.key" test -f "$tmp/state/hub.db" -a "$(stat -c %a "$tmp/state/session.key")" = 600
check "/api/auth/me → the admin user" grep -q '"name":"ci","isAdmin":true' <<<"$(body /api/auth/me)"
check "a viewer isn't an admin" grep -q '"isAdmin":false' <<<"$(curl -s -b "$tmp/viewer" "http://127.0.0.1:$port/api/auth/me")"
check "a forged cookie → 401" test "$(curl -s -o /dev/null -w '%{http_code}' -b "corner_session=$(printf 'a%.0s' {1..64})" "http://127.0.0.1:$port/api/auth/me")" = 401

echo "== two-modules"
home=$(body /)
check "home shows the example-web panel with its greeting" grep -q 'Welcome \$USER<!-- --> from <!-- -->Sam&#x27;s corner \$HOME' <<<"$home"
check "home shows the site name, linking home" grep -q "<h1><a href=\"/\" class=\"site-home\"[^>]*>Sam&#x27;s corner \$HOME</a></h1>" <<<"$home"
check "home has the top bar, the dock and the deck (D-023)" bash -c 'grep -q "data-testid=\"topbar\"" <<<"$1" && grep -q "data-testid=\"dock\"" <<<"$1" && grep -q "data-testid=\"deck\"" <<<"$1"' _ "$home"
check "the dock has example-web, marked as shown" grep -q 'href="/?m=example-web"[^>]*aria-current="page"' <<<"$home"
check "the appearance switch is there" grep -q 'data-testid="mode-toggle"' <<<"$home"
check "GET /api/m/example-web/ping → 200 with the port setting" grep -q '"port":8090' <<<"$(body /api/m/example-web/ping)"
check "route params: echo/hello → hello" grep -q '"word":"hello"' <<<"$(body /api/m/example-web/echo/hello)"
check "POST to a GET route → 405" test "$(status /api/m/example-web/ping -X POST)" = 405
check "unknown route of an enabled module → 404" test "$(status /api/m/example-web/nope)" = 404
check "module without a hub part → 404" test "$(status /api/m/example-worker/x)" = 404
check "health lists example-web" grep -q '"modules":\["example-web"\]' <<<"$(body /api/health)"

echo "== two-modules: admin page (T-023 step 2)"
admin=$(body /admin)
check "an admin sees the Admin link" grep -q 'data-testid="admin-link"' <<<"$home"
check "a viewer doesn't" bash -c '! grep -q "data-testid=\"admin-link\"" <<<"$1"' _ "$(curl -s -b "$tmp/viewer" "http://127.0.0.1:$port/")"
check "/admin for an admin → 200" test "$(status /admin)" = 200
check "/admin for a viewer → 404" test "$(curl -s -b "$tmp/viewer" -o /dev/null -w '%{http_code}' "http://127.0.0.1:$port/admin")" = 404
check "/admin without a session → /login?next=/admin" grep -qiE '^location: /login\?next=(%2F|/)admin' <<<"$(curl -s -o /dev/null -D - "http://127.0.0.1:$port/admin" | tr -d '\r')"
check "admin shows the core version" grep -q "data-testid=\"admin-core\">$(cat VERSION)<" <<<"$admin"
check "admin shows the hub image (dev outside an image)" grep -q 'data-testid="admin-image">dev<' <<<"$admin"
check "admin shows the server's name from hub.json" grep -q "data-testid=\"admin-hostname\"><code>$(hostname -s)<!-- -->.local</code>" <<<"$admin"
check "example-web is built in" grep -q 'data-module="example-web" data-state="builtin"' <<<"$admin"
check "example-worker is on, with no hub part" grep -q 'data-module="example-worker" data-state="on"' <<<"$admin"
check "the Admin link is marked as the current page" grep -q 'href="/admin"[^>]*aria-current="page"' <<<"$admin"

echo "== two-modules: themes in admin (T-023 step 3)"
python3 -c 'import json,sys; t=json.load(open(sys.argv[1])); t.update(id="smoke", name="Smoke test"); t["light"]["accent"]="#123456"; json.dump(t,open(sys.argv[2],"w"))' \
  hub/src/core/themes/corner.json "$tmp/smoke-theme.json"
python3 -c 'import json,sys; t=json.load(open(sys.argv[1])); t["light"]["accent"]="#000; } body { display: none"; json.dump(t,open(sys.argv[2],"w"))' \
  "$tmp/smoke-theme.json" "$tmp/bad-theme.json"
json_post() { curl -s -b "$jar" -o /dev/null -w '%{http_code}' -X "$1" -H 'Content-Type: application/json' "${@:4}" --data-binary "$3" "http://127.0.0.1:$port$2"; }
viewer_status() { curl -s -b "$tmp/viewer" -o /dev/null -w '%{http_code}' "${@:2}" "http://127.0.0.1:$port$1"; }
check "admin page has the Themes section" grep -q 'data-testid="admin-themes"' <<<"$admin"
check "theme list: the default is active" grep -q '"active":"corner"' <<<"$(body /api/admin/themes)"
check "theme list without a session → 401" test "$(anon_status /api/admin/themes)" = 401
check "theme list for a viewer → 403" test "$(viewer_status /api/admin/themes)" = 403
check "a viewer can't add a theme (403)" test "$(viewer_status /api/admin/themes -X POST -H 'Content-Type: application/json' --data-binary "@$tmp/smoke-theme.json")" = 403
check "add a theme → 201" test "$(json_post POST /api/admin/themes "@$tmp/smoke-theme.json")" = 201
check "the same id again → 409" test "$(json_post POST /api/admin/themes "@$tmp/smoke-theme.json")" = 409
check "a theme with CSS in a colour → 400" test "$(json_post POST /api/admin/themes "@$tmp/bad-theme.json")" = 400
check "from another site → 403" test "$(json_post POST /api/admin/themes "@$tmp/smoke-theme.json" -H 'Origin: http://evil.example')" = 403
check "not JSON → 415" test "$(status /api/admin/themes -X POST -d 'id=x')" = 415
check "too big → 413" test "$(json_post POST /api/admin/themes "{\"pad\":\"$(head -c 40000 /dev/zero | tr '\0' a)\"}")" = 413
check "theme.css still the default before picking" grep -q -- '--corner-accent: #2c6b65;' <<<"$(anon_body /api/theme.css)"
check "pick a theme that doesn't exist → 404" test "$(json_post PUT /api/admin/theme '{"id":"nope"}')" = 404
check "a viewer can't pick (403)" test "$(viewer_status /api/admin/theme -X PUT -H 'Content-Type: application/json' -d '{"id":"smoke"}')" = 403
check "pick the new theme → 200" test "$(json_post PUT /api/admin/theme '{"id":"smoke"}')" = 200
check "theme.css serves it (for visitors too)" grep -q -- '--corner-accent: #123456;' <<<"$(anon_body /api/theme.css)"
check "export is a download named after the theme" grep -qi '^content-disposition: attachment; filename="corner-theme-smoke.json"' <<<"$(curl -s -b "$jar" -o /dev/null -D - "http://127.0.0.1:$port/api/admin/themes/smoke" | tr -d '\r')"
check "the export imports back as the same theme" bash -c 'diff <(python3 -c "import json,sys; print(json.dumps(json.load(open(sys.argv[1])), sort_keys=True))" "$1") <(python3 -c "import json,sys; print(json.dumps(json.loads(sys.stdin.read()), sort_keys=True))" <<<"$2")' _ "$tmp/smoke-theme.json" "$(body /api/admin/themes/smoke)"
check "edit keeps the id: a different id in the body → 400" test "$(json_post PUT /api/admin/themes/smoke '{"id":"other"}')" = 400
check "built-in themes can't be edited (409)" test "$(json_post PUT /api/admin/themes/corner "@$tmp/smoke-theme.json")" = 409
check "built-in themes can't be deleted (409)" test "$(status /api/admin/themes/corner -X DELETE)" = 409
check "delete the active theme → 200" test "$(status /api/admin/themes/smoke -X DELETE)" = 200
check "… and theme.css is back to the default" grep -q -- '--corner-accent: #2c6b65;' <<<"$(anon_body /api/theme.css)"

echo "== two-modules: the Clarence theme (T-023 step 4)"
check "the default page has no backdrop or mood" bash -c '! grep -q "data-mood=" <<<"$1"' _ "$(body /)"
check "pick Clarence → 200" test "$(json_post PUT /api/admin/theme '{"id":"clarence"}')" = 200
check "theme.css has a block per mood with its picture" bash -c 'for m in morning noon golden dusk evening night; do grep -q "data-mood=\"$m\"" <<<"$1" && grep -q "/backdrops/canyon/$m.webp" <<<"$1" || exit 1; done' _ "$(anon_body /api/theme.css)"
check "theme.css sets the glass blur" grep -q -- '--corner-blur: 12px;' <<<"$(anon_body /api/theme.css)"
check "Dark → the night mood on <html>" grep -q '<html lang="en" data-mode="dark" data-backdrop="canyon" data-mood="night"' <<<"$(curl -s -b "$jar" -b corner_mode=dark "http://127.0.0.1:$port/")"
check "Light → the morning mood" grep -q 'data-mode="light" data-backdrop="canyon" data-mood="morning"' <<<"$(curl -s -b "$jar" -b corner_mode=light "http://127.0.0.1:$port/")"
check "Auto → a mood from the clock, on the sign-in page too" grep -qE '<html lang="en" data-backdrop="canyon" data-mood="(morning|noon|golden|dusk|evening|night)"' <<<"$(anon_body /login)"
check "the backdrop pictures are served (no sign-in needed)" bash -c 'for m in morning noon golden dusk evening night; do [ "$(curl -s -o /dev/null -w "%{http_code} %{content_type}" "$1/backdrops/canyon/$m.webp")" = "200 image/webp" ] || exit 1; done' _ "http://127.0.0.1:$port"
check "Clarence can't be deleted (409)" test "$(status /api/admin/themes/clarence -X DELETE)" = 409
check "back to corner → 200" test "$(json_post PUT /api/admin/theme '{"id":"corner"}')" = 200

echo "== minimal (example-web on, worker off)"
start "$tmp/minimal/hub/hub.json"
check "the session survives a hub restart" test "$(status /api/auth/me)" = 200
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
check "home explains the missing setup (signed in)" grep -q 'data-testid="setup-needed"' <<<"$(body /)"
check "… but not to a visitor who isn't signed in" bash -c '! grep -q "setup-needed" <<<"$1"' _ "$(anon_body /)"
check "health → 503" test "$(status /api/health)" = 503
check "module API → 404" test "$(status /api/m/example-web/ping)" = 404

echo "== example-web turned off"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["modules"]=[m for m in d["modules"] if m["id"]!="example-web"]; json.dump(d,open(sys.argv[2],"w"))' \
  "$tmp/two-modules/hub/hub.json" "$tmp/off.json"
start "$tmp/off.json"
check "panel hidden" bash -c '! grep -q "data-module=\"example-web\"" <<<"$1"' _ "$(body /)"
check "its API → 404" test "$(status /api/m/example-web/ping)" = 404

echo "== sign out"
start "$tmp/two-modules/hub/hub.json"
check "another site can't sign you out (403)" test "$(status /api/auth/logout -X POST -H 'Origin: http://evil.example' -H 'Sec-Fetch-Site: cross-site')" = 403
check "… and the session still works" test "$(status /api/auth/me)" = 200
cp "$jar" "$tmp/old-jar"
check "sign out → 303 to /login" grep -qi '^location: /login' <<<"$(curl -s -b "$jar" -c "$jar" -o /dev/null -D - -X POST "http://127.0.0.1:$port/api/auth/logout" | tr -d '\r')"
check "the old cookie no longer works (ended on the server)" test "$(curl -s -b "$tmp/old-jar" -o /dev/null -w '%{http_code}' "http://127.0.0.1:$port/api/auth/me")" = 401

echo "== series and movies panels (T-024 D)"
check "sign in again (the last section signed out)" test "$(sign_in ci ci-pass)" = 200
check "two-modules: no series library there → 404" test "$(status /api/library/series)" = 404
check "two-modules: no series details there → 404" test "$(status /details/tv/95396)" = 404
check "two-modules: no poster proxy without a media module → 404" test "$(status /api/img/jellyfin/0123456789abcdef0123456789abcdef)" = 404
start "$tmp/media/hub/hub.json"
sev=0123456789abcdef0123456789abcdef
series=$(body '/?m=series')
check "the dock is the fixed bottom bar, with each module's icon (Clarence's layout)" bash -c 'grep -q "class=\"dock-bar\"" <<<"$1" && grep -qE "data-dock=\"series\"><span class=\"dock-icon\" aria-hidden=\"true\"><svg" <<<"$1"' _ "$series"
check "the dock has Series and Movies" bash -c 'grep -q "href=\"/?m=series\"" <<<"$1" && grep -q "href=\"/?m=movies\"" <<<"$1"' _ "$series"
check "Series shows the Shows library from Jellyfin" grep -q 'data-testid="library-series"' <<<"$series"
check "… with Severance linking to its details" grep -q '<a href="/details/tv/95396">' <<<"$series"
check "… and its poster through the hub" grep -q "src=\"/api/img/jellyfin/$sev?maxWidth=300\"" <<<"$series"
check "… and a search box" grep -q 'data-testid="search-series"' <<<"$series"
check "the library panels take the whole width" grep -q 'class="panel panel-wide" data-module="series" data-panel="library"' <<<"$series"
found=$(body '/?m=series&q=s')
check "search: Sonarr's results" bash -c 'grep -q "data-testid=\"search-results\"" <<<"$1" && grep -q "Pluribus" <<<"$1"' _ "$found"
check "search: Severance marked as in the library" grep -q 'data-key="tv:95396"><a href="/details/tv/95396">.*In your library' <<<"$found"
check "search: nothing found says so" grep -q 'data-testid="search-empty"' <<<"$(body '/?m=series&q=zzz')"
movies=$(body '/?m=movies')
check "Movies: an item with no TMDB id links to Jellyfin on the hub's own host" grep -q 'href="http://127.0.0.1:8096/web/#/details?id=fedcba9876543210fedcba9876543210"' <<<"$movies"
dune=$(body '/?m=movies&q=dune' | sed 's|</li>|\n|g' | grep 'data-key="movie:438631"')
check "Movies search: Dune, not in the library, a card-sized TMDB poster" bash -c 'grep -q "https://image.tmdb.org/t/p/w342/d5.jpg" <<<"$1" && ! grep -q "data-testid=\"in-library\"" <<<"$1"' _ "$dune"
check "the pages never show a key" bash -c '! grep -qE "fake-(jf|sonarr|radarr)-key" <<<"$1$2$3"' _ "$series" "$found" "$movies"
check "GET /api/library/series → Severance" grep -q '"title":"Severance"' <<<"$(body /api/library/series)"
check "… without a session → 401" test "$(anon_status /api/library/series)" = 401
check "/api/library/anime (not on) → 404" test "$(status /api/library/anime)" = 404
check "GET /api/search?q=sev → series results, movies empty" bash -c 'grep -q "\"series\":\[{" <<<"$1" && grep -q "\"movies\":\[\]" <<<"$1"' _ "$(body '/api/search?q=sev')"
check "/api/search?kind=movies&q=dune → only movies" bash -c 'grep -q "\"movies\":\[{" <<<"$1" && ! grep -q "\"series\"" <<<"$1"' _ "$(body '/api/search?kind=movies&q=dune')"
check "… without a session → 401" test "$(anon_status '/api/search?q=sev')" = 401
check "poster through the hub → 200 image/png" test "$(curl -s -b "$jar" -o /dev/null -w '%{http_code} %{content_type}' "http://127.0.0.1:$port/api/img/jellyfin/$sev")" = "200 image/png"
check "… without a session → 401" test "$(anon_status "/api/img/jellyfin/$sev")" = 401
check "… a bad id → 400" test "$(status '/api/img/jellyfin/..%2Fetc')" = 400
check "… an unknown id → 404" test "$(status /api/img/jellyfin/ffffffffffffffffffffffffffffffff)" = 404
show=$(body /details/tv/95396)
check "details: a show with its seasons (no specials) and network" grep -q 'data-testid="details-facts">2022 · 2 seasons · about 49 min an episode · Apple TV<' <<<"$show"
check "details: the dock is there, with Series marked" grep -q 'href="/?m=series"[^>]*aria-current="page"' <<<"$show"
check "the footer always takes the shell's last row (pages without a dock)" bash -c 'css=$(grep -oE "/_next/static/[^\"]+\.css" <<<"$1" | head -1); curl -s "$2$css" | grep -qE "\.footer\{[^}]*grid-row:-2/-1"' _ "$show" "http://127.0.0.1:$port"
check "details: in the library, with Play in Jellyfin" bash -c 'grep -q "data-testid=\"play-in-jellyfin\"" <<<"$1" && grep -q "details?id=0123456789abcdef0123456789abcdef" <<<"$1"' _ "$show"
check "details: a movie not in the library says adding comes later" grep -q 'data-testid="not-in-library"' <<<"$(body /details/movie/438631)"
check "details: an unknown movie → 404" test "$(status /details/movie/5)" = 404
check "details: a bad type or id → 404" bash -c '[ "$1" = 404 ] && [ "$2" = 404 ]' _ "$(status /details/book/1)" "$(status /details/tv/abc)"
check "details without a session → sign-in, coming back after" grep -qiE '^location: /login\?next=(%2F|/)details' <<<"$(curl -s -o /dev/null -D - "http://127.0.0.1:$port/details/tv/95396" | tr -d '\r')"
keys=no start "$tmp/media/hub/hub.json"
check "no keys: the panel says what to run" grep -q 'corner logins set jellyfin' <<<"$(body '/?m=series')"
check "no keys: /api/library/series → 503" test "$(status /api/library/series)" = 503
check "no keys: the poster proxy → 503" test "$(status "/api/img/jellyfin/$sev")" = 503
start "$tmp/two-modules/hub/hub.json"

echo "== Jellyfin's wizard not done"
kill "$jf_pid"; wait "$jf_pid" 2>/dev/null || true
FAKE_JF_WIZARD=0 PORT=$jf_port python3 -I scripts/fake-jellyfin.py &
jf_pid=$!
sleep 0.5
check "sign-in page says to finish Jellyfin's setup" grep -q 'data-testid="jellyfin-setup-needed"' <<<"$(anon_body /login)"
kill "$jf_pid"; wait "$jf_pid" 2>/dev/null || true; jf_pid=""
check "Jellyfin down: sign-in page says so" grep -q 'data-testid="jellyfin-unreachable"' <<<"$(anon_body /login)"
check "Jellyfin down: sign-in → 502" test "$(sign_in ci ci-pass "$tmp/nojar")" = 502

echo "== state folder can't be written"
kill "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true; pid=""
mkdir "$tmp/ro" && chmod 500 "$tmp/ro"
if HUB_CONFIG=$tmp/two-modules/hub/hub.json HUB_STATE=$tmp/ro/state PORT=$port HOSTNAME=127.0.0.1 timeout 20 node "$server" >"$tmp/ro.log" 2>&1; then rc=0; else rc=$?; fi
check "hub stops (exit $rc) instead of serving without a database" test "$rc" = 1
check "and says why" grep -q "hub can't start: its database" "$tmp/ro.log"

exit "$fail"
