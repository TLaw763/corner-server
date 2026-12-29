#!/usr/bin/env bash
# Hub smoke test (T-005, D-005 layer 1): start the built standalone hub with
# each example site's hub.json and check what it shows and answers, and the
# sign-in (T-022) against scripts/fake-jellyfin.py, and the series and movies
# panels (T-024) against the same fake standing in for Sonarr and Radarr,
# and requests and downloads (T-025) with it standing in for Seerr too.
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
port=${SMOKE_PORT:-3099} jf_port=${SMOKE_JF_PORT:-18196}   # override where other ports are closed (imac-server: 3150, 3151)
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

# The media keys (T-024); `keys=no start …` starts the hub without them,
# `seerr=no start …` without only Seerr's (T-025).
start() {  # start <hub.json path>
  [[ -n $pid ]] && { kill "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true; }
  local jk=fake-jf-key sk=fake-sonarr-key rk=fake-radarr-key ek=fake-seerr-key pk=fake-prowlarr-key qp=fake-qbit-pass
  [[ ${keys:-yes} == no ]] && jk="" sk="" rk="" ek="" pk="" qp=""
  [[ ${seerr:-yes} == no ]] && ek=""
  JELLYFIN_API_KEY=$jk SONARR_API_KEY=$sk RADARR_API_KEY=$rk SEERR_API_KEY=$ek \
    SONARR_URL=http://127.0.0.1:$jf_port RADARR_URL=http://127.0.0.1:$jf_port SEERR_URL=http://127.0.0.1:$jf_port \
    PROWLARR_API_KEY=$pk PROWLARR_URL=http://127.0.0.1:$jf_port QBIT_PASSWORD=$qp QBIT_URL=http://127.0.0.1:$jf_port \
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
# … and with downloads on (T-025): requests and the Downloads dock item.
mkdir -p "$tmp/dl-site"
printf '[site]\nname = "Downloads test"\n\n[modules.series]\n\n[modules.movies]\n\n[modules.downloads]\n' >"$tmp/dl-site/site.toml"
cli/bin/corner render --site "$tmp/dl-site/site.toml" --out "$tmp/dl" >/dev/null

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
check "no backups.json (an older corner): no Backups section" bash -c '! grep -q "data-testid=\"admin-backups\"" <<<"$1"' _ "$admin"
echo '{"schema":1,"count":2,"nightly":true,"elsewhere":false,"last":{"made":"2020-01-01T02:15:00+00:00","bytes":52428800,"notes":0}}' > "$tmp/two-modules/hub/backups.json"
admin=$(body /admin)
check "admin shows the last backup and that it is old (T-042)" bash -c 'grep -qi "dateTime=\"2020-01-01T02:15:00.000Z\"" <<<"$1" && grep -q "more than 48 hours old" <<<"$1" && grep -q "only on this server" <<<"$1"' _ "$admin"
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
mkdir -p "$tmp/anime-site"
printf '[site]\nname = "Anime test"\n\n[modules.series]\n\n[modules.anime]\n\n[modules.movies]\n' >"$tmp/anime-site/site.toml"
cli/bin/corner render --site "$tmp/anime-site/site.toml" --out "$tmp/anime" >/dev/null
check "the dock has Series and Movies" bash -c 'grep -q "href=\"/?m=series\"" <<<"$1" && grep -q "href=\"/?m=movies\"" <<<"$1"' _ "$series"
check "Series shows the Shows library from Jellyfin" grep -q 'data-testid="library-series"' <<<"$series"
check "… with Severance linking to its details" grep -q '<a href="/details/tv/95396">' <<<"$series"
check "… and its poster through the hub" grep -q "src=\"/api/img/jellyfin/$sev?maxWidth=300\"" <<<"$series"
check "… and a search box" grep -q 'data-testid="search-series"' <<<"$series"
check "the library panels take the whole width" grep -q 'class="panel panel-wide" data-module="series" data-panel="library"' <<<"$series"
found=$(body '/?m=series&q=s')
check "search: Sonarr's results" bash -c 'grep -q "data-testid=\"search-results\"" <<<"$1" && grep -q "Pluribus" <<<"$1"' _ "$found"

echo "== Home (T-035, D-031)"
home=$(body /)
check "the hub opens on Home" grep -q 'href="/?m=home"[^>]*aria-current="page"' <<<"$home"
check "… in the middle of the dock: Series, Home, Movies (D-023)" grep -qE 'data-dock="series".*data-dock="home".*data-dock="movies"' <<<"$home"
check "Continue watching: Severance S1 · E1 at 30%, with Resume" bash -c 'grep -q "data-testid=\"home-resume\"" <<<"$1" && grep -q "S1 · E1 · Good News About Hell" <<<"$1" && grep -q "aria-valuenow=\"30\"" <<<"$1" && grep -q "data-testid=\"home-play\">Resume<" <<<"$1"' _ "$home"
check "… the show's poster through the hub, and its details page from the show's TMDB id" bash -c 'grep -q "src=\"/api/img/jellyfin/$2?maxWidth=300\"" <<<"$1" && grep -q "<a href=\"/details/tv/95396\">" <<<"$1"' _ "$home" "$sev"
check "Next up: S1 · E2 · Half Loop" bash -c 'grep -q "data-testid=\"home-next-up\"" <<<"$1" && grep -q "S1 · E2 · Half Loop" <<<"$1"' _ "$home"
check "Recently added: Severance and Home video" bash -c 'grep -q "data-testid=\"home-latest\"" <<<"$1" && grep -q "Home video" <<<"$1"' _ "$home"
check "no downloads module: no Downloading now or Your requests" bash -c '! grep -q "data-module=\"downloads\"" <<<"$1"' _ "$home"
sign_in viewer viewer-pass "$tmp/home-viewer" >/dev/null
check "a viewer who has watched nothing gets one plain line" bash -c 'grep -q "data-testid=\"home-empty\"" <<<"$1" && ! grep -q "Good News About Hell" <<<"$1"' _ "$(curl -s -b "$tmp/home-viewer" "http://127.0.0.1:$port/")"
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
echo "== anime (T-026)"
check "anime off: Shows still has what's in the anime folder" grep -q 'data-key="tv:209867"' <<<"$series"
start "$tmp/anime/hub/hub.json"
anime=$(body '/?m=anime')
check "the dock has Anime, with its icon" grep -qE 'data-dock="anime"><span class="dock-icon" aria-hidden="true"><svg|data-dock="anime"[^>]*><span class="dock-icon"' <<<"$anime"
check "Anime shows the anime folder only" bash -c 'grep -q "data-testid=\"library-anime\"" <<<"$1" && grep -q "data-key=\"tv:209867\"" <<<"$1" && ! grep -q "data-key=\"tv:95396\"" <<<"$1"' _ "$anime"
check "Series leaves it out" bash -c 'grep -q "data-key=\"tv:95396\"" <<<"$1" && ! grep -q "data-key=\"tv:209867\"" <<<"$1"' _ "$(body '/?m=series')"
check "anime search: only anime" bash -c 'grep -q "data-key=\"tv:209867\"" <<<"$1" && ! grep -q "Severance" <<<"$1"' _ "$(body '/?m=anime&q=e')"
check "anime search: nothing found points to all shows" grep -q 'href="/?m=series&amp;q=severance"' <<<"$(body '/?m=anime&q=severance')"
check "GET /api/library/anime → Frieren; /api/search?kind=anime too" bash -c 'grep -q "\"title\":\"Frieren\"" <<<"$1" && grep -q "\"anime\":\[{" <<<"$2"' _ "$(body /api/library/anime)" "$(body '/api/search?kind=anime&q=frieren')"
fdet=$(body /details/tv/209867)
check "an anime's details page goes back to Anime" bash -c 'grep -q "<a href=\"/?m=anime\">" <<<"$1" && grep -q "href=\"/?m=anime\"[^>]*aria-current=\"page\"" <<<"$1"' _ "$fdet"
check "… another show's still goes back to Series" grep -q '<a href="/?m=series">' <<<"$(body /details/tv/95396)"
keys=no start "$tmp/media/hub/hub.json"
check "no keys: the panel says what to run" grep -q 'corner logins set jellyfin' <<<"$(body '/?m=series')"
check "no keys: /api/library/series → 503" test "$(status /api/library/series)" = 503
check "no keys: the poster proxy → 503" test "$(status "/api/img/jellyfin/$sev")" = 503

echo "== requests and downloads (T-025 C)"
check "media site without downloads: no Request button on search" bash -c '! grep -q "data-testid=\"request-button\"" <<<"$1"' _ "$(body '/?m=movies&q=dune')"
check "… POST /api/request → 404" test "$(status /api/request -X POST -H "Origin: http://127.0.0.1:$port" -d type=movie -d id=438631)" = 404
check "… GET /api/activity → 404" test "$(status /api/activity)" = 404
start "$tmp/dl/hub/hub.json"
here="Origin: http://127.0.0.1:$port"
ask() {  # ask <jar> <curl args…>: POST a request form, print "<status> <location>"
  local j=$1; shift
  curl -s -b "$j" -o /dev/null -w '%{http_code} %{redirect_url}' -H "$here" "$@" "http://127.0.0.1:$port/api/request"
}
dock=$(body '/?m=downloads')
check "the dock has Downloads, with its icon" grep -qE 'data-dock="downloads"><span class="dock-icon" aria-hidden="true"><svg' <<<"$dock"
check "Downloads: Pluribus S01E03 at 40%, 12 min left" bash -c 'grep -q "data-testid=\"downloads\"" <<<"$1" && grep -q "Pluribus" <<<"$1" && grep -q "S01E03 · Grenade" <<<"$1" && grep -q "Downloading · 40% · 12 min left" <<<"$1"' _ "$dock"
check "… linking to its details" grep -q '<a href="/details/tv/225171">Pluribus</a>' <<<"$dock"
check "Arrived lately: Severance S01E01" bash -c 'grep -q "data-testid=\"arrivals\"" <<<"$1" && grep -q "S01E01 · Good News About Hell" <<<"$1"' _ "$dock"
check "Still looking: two Pluribus episodes, not searched for yet (T-040)" bash -c 'grep -q "data-testid=\"looking\"" <<<"$1" && grep -q "2 episodes · Not searched for yet" <<<"$1"' _ "$dock"
check "a stuck download says why, and links an admin to Sonarr's queue" bash -c 'grep -q "Sonarr says: Episode 1x04 was not found" <<<"$1" && grep -q "href=\"http://127.0.0.1:8989/activity/queue\"" <<<"$1"' _ "$dock"
stuck=$(sed 's|<article |\n<article |g' <<<"$dock" | grep 'data-panel="stuck"') moving=$(sed 's|<article |\n<article |g' <<<"$dock" | grep 'data-panel="queue"')
check "Needs a look has the three stuck ones, Downloading only what moves (T-059)" bash -c '[ "$(grep -o "data-state=\"attention\"" <<<"$1" | wc -l)" = 3 ] && grep -q "Grenade" <<<"$2" && ! grep -q "attention\|Severance" <<<"$2"' _ "$stuck" "$moving"
check "… with the usual reasons in plain words" bash -c 'grep -q "Already in the library in the same or better quality" <<<"$1" && grep -q "1% downloaded" <<<"$1" && grep -q "Nobody is sharing it right now" <<<"$1"' _ "$stuck"
check "… and says every search source is paused" grep -q 'data-testid="no-sources"' <<<"$dock"
pdet=$(body /details/tv/225171)
check "details: Pluribus says what it's still looking for, and why" bash -c 'grep -q "Still looking for 2 episodes" <<<"$1" && grep -q "data-testid=\"no-sources\"" <<<"$1"' _ "$pdet"
act=$(body /api/activity)
check "GET /api/activity → the queue and history" bash -c 'grep -q "\"downloading\":\[{" <<<"$1" && grep -q "\"percent\":40" <<<"$1" && grep -q "\"title\":\"Severance\"" <<<"$1"' _ "$act"
check "… without a session → 401" test "$(anon_status /api/activity)" = 401
found=$(body '/?m=series&q=s' | sed 's|</li>|\n|g')
check "search: Pluribus shows Downloading 40%" grep -q 'data-key="tv:225171".*data-status="downloading">Downloading 40%' <<<"$found"
check "search: Severance stays In your library, no Request" bash -c 'l=$(grep "data-key=\"tv:95396\"" <<<"$1"); grep -q "In your library" <<<"$l" && ! grep -q "request" <<<"$l"' _ "$found"
check "search: the downloads-module notice is gone" bash -c '! grep -q "comes with the downloads module" <<<"$1"' _ "$found"
dune=$(body '/?m=movies&q=dune' | sed 's|</li>|\n|g' | grep 'data-key="movie:438631"')
check "search: Dune has a one-click Request form back to the search" bash -c 'grep -q "action=\"/api/request\"" <<<"$1" && grep -q "name=\"back\" value=\"/?m=movies&amp;q=dune\"" <<<"$1"' _ "$dune"
mdet=$(body /details/movie/438631)
check "details: Dune has a Request button, not the old notice" bash -c 'grep -q "data-testid=\"request-button\"" <<<"$1" && ! grep -q "data-testid=\"not-in-library\"" <<<"$1"' _ "$mdet"
check "request from another site → 403" test "$(status /api/request -X POST -H 'Origin: http://evil.example' -d type=movie -d id=438631)" = 403
check "request without a session → 401" test "$(anon_status /api/request -X POST -H "$here" -d type=movie -d id=438631)" = 401
check "request with a bad id → 400" test "$(status /api/request -X POST -H "$here" -d type=movie -d id=abc)" = 400
check "request with a bad season → 400" test "$(status /api/request -X POST -H "$here" -d type=tv -d id=95396 -d season=0)" = 400
check "admin asks for Dune → 303 back to the search, requested at once (D-030)" test "$(ask "$jar" -d type=movie -d id=438631 --data-urlencode 'back=/?m=movies&q=dune')" = "303 http://127.0.0.1:$port/?m=movies&q=dune&req=requested"
check "… the card now says Requested, no button" bash -c 'grep -q "data-status=\"requested\">Requested" <<<"$1" && ! grep -q "request-button" <<<"$1"' _ "$(body '/?m=movies&q=dune' | sed 's|</li>|\n|g' | grep 'data-key="movie:438631"')"
check "… and so does its page" grep -q 'data-status="requested">Requested' <<<"$(body /details/movie/438631)"
check "asking again from search: back to the search with an outcome code only" test "$(ask "$jar" -d type=movie -d id=438631 --data-urlencode 'back=/?m=movies&q=dune')" = "303 http://127.0.0.1:$port/?m=movies&q=dune&req=exists"
check "… and the search says so, in the hub's words" grep -q 'data-outcome="exists" role="status">That has already been asked for.' <<<"$(body '/?m=movies&q=dune&req=exists')"
check "the details page shows the same outcome" grep -q 'data-outcome="exists" role="status">That has already been asked for.' <<<"$(body '/details/movie/438631?req=exists')"
# (Next keeps the URL itself in its router data, the self.__next_f scripts; that isn't shown.)
check "a link can't put its own words on the page" bash -c 'v=${1%%"<script>(self.__next_f"*}; grep -q "data-outcome=\"refused\" role=\"status\">Seerr refused the request. An admin can see why in Seerr.<" <<<"$v" && ! grep -q "evil.example" <<<"$v" && ! grep -q "data-testid=\"request-outcome\"" <<<"$2"' _ "$(body '/details/movie/438631?req=refused&why=Re-enter+your+password+at+evil.example')" "$(body '/details/movie/438631?req=whatever')"
check "a back to another site is ignored" test "$(ask "$jar" -d type=movie -d id=438631 -d back=//evil.example/x)" = "303 http://127.0.0.1:$port/?req=exists"
check "JSON: asking again → 409 with Seerr's words" bash -c '[[ $1 == *"already exists"* ]]' _ "$(body /api/request -X POST -H "$here" -H 'Content-Type: application/json' -d '{"type":"movie","id":438631}')"
vjar=$tmp/viewer-jar
check "viewer signs in" test "$(sign_in viewer viewer-pass "$vjar")" = 200
sdet=$(curl -s -b "$vjar" "http://127.0.0.1:$port/details/tv/95396")
check "details: Severance's seasons, 1 available, 2 ticked to ask for, no specials" bash -c 'grep -q "data-season=\"1\"><span class=\"season-done\">Season 1 <span class=\"tag status status-available\"" <<<"$1" && grep -q "name=\"season\" checked=\"\" value=\"2\"" <<<"$1" && ! grep -q "data-season=\"0\"" <<<"$1"' _ "$sdet"
check "viewer asks for season 2 → waits for an admin (D-030)" test "$(ask "$vjar" -d type=tv -d id=95396 -d season=2)" = "303 http://127.0.0.1:$port/details/tv/95396?req=waiting"
sdet=$(curl -s -b "$vjar" "http://127.0.0.1:$port/details/tv/95396?req=waiting")
check "… the page says so, and season 2 is Waiting for approval" bash -c 'grep -q "data-outcome=\"waiting\"" <<<"$1" && grep -q "Season 2 <span class=\"tag status status-waiting\"" <<<"$1" && grep -q "seasons-all-asked" <<<"$1"' _ "$sdet"
check "a show with no season ticked → back with req=seasons" test "$(ask "$jar" -d type=tv -d id=225171)" = "303 http://127.0.0.1:$port/details/tv/225171?req=seasons"
home=$(body /)
check "Home: Downloading now, Pluribus at 40%, and a link to all downloads" bash -c 'grep -q "data-testid=\"home-downloads\"" <<<"$1" && grep -q "Pluribus" <<<"$1" && grep -q "data-testid=\"home-all-downloads\" href=\"/?m=downloads\"\|href=\"/?m=downloads\" data-testid=\"home-all-downloads\"" <<<"$1"' _ "$home"
check "Home: the admin's own requests: Dune, Requested" bash -c 'r=$(sed "s|</ul>|\n|g" <<<"$1" | grep "data-testid=\"home-requests\""); grep -q "Dune" <<<"$r" && grep -q "status-requested" <<<"$r" && ! grep -q "Season 2" <<<"$r"' _ "$home"
check "Home: stuck ones are counted, not listed (T-059)" bash -c 'grep -q "data-testid=\"home-stuck\"> · 3 need a look" <<<"$1" && ! grep -q "download-why" <<<"$1"' _ "$home"
vhome=$(curl -s -b "$vjar" "http://127.0.0.1:$port/")
check "Home: the viewer sees only their own: Severance Season 2, Waiting for approval" bash -c 'r=$(sed "s|</ul>|\n|g" <<<"$1" | grep "data-testid=\"home-requests\""); grep -q "Severance" <<<"$r" && grep -q "Season 2" <<<"$r" && grep -q "status-waiting" <<<"$r" && ! grep -q "Dune" <<<"$r"' _ "$vhome"
check "the pages never show the Seerr key" bash -c '! grep -q "fake-seerr-key" <<<"$1$2$3$4"' _ "$dock" "$mdet" "$sdet" "$act"
seerr=no start "$tmp/dl/hub/hub.json"
check "no Seerr key: details say what to run, and no button" bash -c 'grep -q "data-testid=\"request-problem\">Requests aren&#x27;t set up yet. On the server: corner logins set seerr" <<<"$1" && ! grep -q "request-button" <<<"$1"' _ "$(body /details/movie/438631)"
check "… search still works, without statuses or buttons" bash -c 'grep -q "Pluribus" <<<"$1" && ! grep -qE "request-(button|seasons)|data-status" <<<"$1"' _ "$(body '/?m=series&q=s')"
keys=no start "$tmp/dl/hub/hub.json"
check "no keys: Downloads says which key is missing" grep -q 'no working Sonarr key' <<<"$(body '/?m=downloads')"
nokeys_home=$(body /)
check "no keys: Home says what's wrong once, and Downloading now says which key" bash -c '[[ $(grep -o "corner logins set jellyfin" <<<"${1%%"<script>(self.__next_f"*}" | wc -l) == 1 ]] && grep -q "no working Sonarr key" <<<"$1" && ! grep -q "data-testid=\"home-empty\"" <<<"$1"' _ "$nokeys_home"
check "no keys: the sign-in list says what to run, for each app" bash -c '[ "$(grep -o "corner up" <<<"$1" | wc -l)" = 4 ]' _ "$(body /api/admin/sign-in)"

echo "== the download apps' sign-in in admin (T-046)"
start "$tmp/dl/hub/hub.json"
sin=/api/admin/sign-in
app_on() { body $sin | python3 -c 'import json,sys;print(" ".join("{id}={on}".format(**a) for a in json.load(sys.stdin)["apps"]))'; }
turn() { status $sin -X PUT -H "$here" -H 'Content-Type: application/json' -d "$1"; }
check "admin has the section" grep -q 'data-testid="admin-sign-in"' <<<"$(body /admin)"
check "all four start off" test "$(app_on)" = "sonarr=False radarr=False prowlarr=False qbittorrent=False"
check "… without a session → 401, for a viewer → 403" test "$(anon_status $sin) $(curl -s -b "$vjar" -o /dev/null -w '%{http_code}' "http://127.0.0.1:$port$sin")" = "401 403"
check "a viewer can't change it (403)" test "$(curl -s -b "$vjar" -o /dev/null -w '%{http_code}' -X PUT -H "$here" -H 'Content-Type: application/json' -d '{"app":"sonarr","on":false}' "http://127.0.0.1:$port$sin")" = 403
check "… nor can another site (403)" test "$(status $sin -X PUT -H 'Origin: http://evil.example' -H 'Content-Type: application/json' -d '{"app":"sonarr","on":false}')" = 403
check "a short password → 400" test "$(turn '{"app":"sonarr","on":true,"username":"sam","password":"short"}')" = 400
check "an app that isn't there → 404" test "$(turn '{"app":"jellyfin","on":false}')" = 404
check "turn on Sonarr, Prowlarr and qBittorrent" test "$(turn '{"app":"sonarr","on":true,"username":"sam","password":"smoke-Pass-1"}') $(turn '{"app":"prowlarr","on":true,"username":"sam","password":"smoke-Pass-2"}') $(turn '{"app":"qbittorrent","on":true}')" = "200 200 200"
check "… those three, not Radarr" test "$(app_on)" = "sonarr=True radarr=False prowlarr=True qbittorrent=True"
check "… the hub never repeats the password or its hash" bash -c '! grep -q "smoke-Pass" <<<"$1$2"' _ "$(body $sin)" "$(body /admin)"
check "the hub still reads Sonarr's queue" grep -q '"percent":40' <<<"$(body /api/activity)"
check "turn Sonarr off again" test "$(turn '{"app":"sonarr","on":false}') $(app_on)" = "200 sonarr=False radarr=False prowlarr=True qbittorrent=True"
qlogin() { curl -s -b "$1" -X POST -H "$here" -H 'Content-Type: application/json' -d '{}' "http://127.0.0.1:$port$sin/qbittorrent"; }
check "an admin can see qBittorrent's login, a viewer can't" bash -c '[[ $1 == *fake-qbit-pass* && $2 != *fake-qbit-pass* ]]' _ "$(qlogin "$jar")" "$(qlogin "$vjar")"
check "… not by a link (GET → 405), and the admin page doesn't hold it" bash -c '[ "$1" = 405 ] && ! grep -q "fake-qbit-pass\|fake-prowlarr-key" <<<"$2"' _ "$(status $sin/qbittorrent)" "$(body /admin)"
start "$tmp/two-modules/hub/hub.json"
check "no download apps here: no section, an empty list" bash -c '! grep -q "admin-sign-in" <<<"$1" && [ "$2" = "{\"apps\":[]}" ]' _ "$(body /admin)" "$(body $sin)"

echo "== anime audio (T-039)"
mkdir -p "$tmp/audio-site"
printf '[site]\nname = "Audio test"\n\n[modules.series]\n\n[modules.anime]\naudio = "japanese"\n\n[modules.downloads]\n' >"$tmp/audio-site/site.toml"
cli/bin/corner render --site "$tmp/audio-site/site.toml" --out "$tmp/audio" >/dev/null
sign_in ci ci-pass >/dev/null; start "$tmp/audio/hub/hub.json"; sign_in ci ci-pass >/dev/null
sign_in viewer viewer-pass "$tmp/audio-viewer" >/dev/null
fake() { curl -s -H 'X-Api-Key: fake-sonarr-key' "http://127.0.0.1:$jf_port$1"; }
last_profile() { curl -s -H 'X-Api-Key: fake-seerr-key' "http://127.0.0.1:$jf_port/api/v1/request?take=1" | python3 -c 'import json,sys;print(json.load(sys.stdin)["results"][0]["profileId"])'; }
new=$(body /details/tv/207564)
check "a new anime: pick its audio, original ticked, no 'whatever'" bash -c 'grep -q "data-testid=\"audio-choice\"" <<<"$1" && grep -qE "<input type=\"radio\"[^>]*(checked=\"\"[^>]*value=\"japanese\"|value=\"japanese\"[^>]*checked=\"\")" <<<"$1" && grep -q "value=\"dub\"" <<<"$1" && ! grep -q "value=\"any\"" <<<"$1"' _ "$new"
check "a show that isn't anime has no audio choice" bash -c '! grep -q "audio-choice" <<<"$1"' _ "$(body /details/tv/95396)"
check "an admin asks for the English dub: Seerr gets that profile" bash -c '[[ $1 == "303 "*"req=requested" ]] && [ "$2" = 7 ]' _ "$(ask "$jar" -d type=tv -d id=207564 -d season=1 -d audio=dub)" "$(last_profile)"
check "someone else asks for both: it waits, and still has the profile" bash -c '[[ $1 == "303 "*"req=waiting" ]] && [ "$2" = 9 ]' _ "$(ask "$tmp/audio-viewer" -d type=tv -d id=207564 -d season=2 -d audio=dual)" "$(last_profile)"
check "a made-up audio → 400" test "$(status /api/request -X POST -H "$here" -d type=tv -d id=207564 -d season=1 -d audio=klingon)" = 400
have=$(body /details/tv/209867)
check "an anime Sonarr has shows its audio, and an admin can change it" bash -c 'grep -q "data-audio=\"dub\"" <<<"$1" && grep -q "data-testid=\"audio-form\"" <<<"$1"' _ "$have"
check "… others see it but can't change it" bash -c 'grep -q "data-audio=\"dub\"" <<<"$1" && ! grep -q "audio-form" <<<"$1"' _ "$(curl -s -b "$tmp/audio-viewer" "http://127.0.0.1:$port/details/tv/209867")"
audio() { curl -s -b "$1" -o /dev/null -w '%{http_code} %{redirect_url}' -H "${here2:-$here}" "${@:2}" "http://127.0.0.1:$port/api/audio"; }
check "POST /api/audio by someone who isn't an admin → 403, nothing changed" bash -c '[[ $1 == "403 "* ]] && grep -q "\"qualityProfileId\": 7" <<<"$2"' _ "$(audio "$tmp/audio-viewer" -d id=209867 -d audio=japanese)" "$(fake /api/v3/series)"
check "… from another site → 403" bash -c '[[ $1 == "403 "* ]]' _ "$(here2='Origin: http://evil.example' audio "$jar" -d id=209867 -d audio=japanese)"
check "… without a session → 401" test "$(anon_status /api/audio -X POST -H "$here" -d id=209867 -d audio=japanese)" = 401
check "an admin changes it: the profile only, no search" bash -c '[[ $1 == "303 "*"/details/tv/209867?req=audio-changed" ]] && grep -q "\"qualityProfileId\": 8" <<<"$2" && [ "$3" = "[]" ]' _ "$(audio "$jar" -d id=209867 -d audio=japanese)" "$(fake /api/v3/series)" "$(fake /test/searched)"
check "… with replacements: Sonarr searches" bash -c '[[ $1 == *"req=audio-searching" ]] && [ "$2" = "[2]" ]' _ "$(audio "$jar" -d id=209867 -d audio=dub -d search=1)" "$(fake /test/searched)"
check "… a show Sonarr doesn't have" bash -c '[[ $1 == *"req=audio-missing" ]]' _ "$(audio "$jar" -d id=207564 -d audio=dub)"

echo "== shows Sonarr has no TMDB id for (T-058)"
card() { sed 's|<li |\n<li |g; s|</ul>|\n|g' <<<"$1" | grep "data-key=\"$2\""; }   # card <page> <key>
reborn=$(card "$(body '/?m=anime&q=reborn')" tv:45857)
check "search: Reborn gets its id from Seerr: a link and Request…" bash -c 'grep -q "<a href=\"/details/tv/45857\">" <<<"$1" && grep -q "data-testid=\"request-seasons\"" <<<"$1"' _ "$reborn"
digimon=$(card "$(body '/?m=anime&q=digimon')" tv:tvdb:459436)
check "search: one Seerr doesn't know says so, without a button" bash -c 'grep -q "data-testid=\"no-request\">Can&#x27;t be requested: Seerr doesn&#x27;t know this one" <<<"$1" && ! grep -q "request-seasons\|<a " <<<"$1"' _ "$digimon"
rdet=$(body /details/tv/45857)
check "details: opens by TMDB id, with Seerr's seasons and the audio choice" bash -c 'grep -q "Katekyo Hitman Reborn!" <<<"$1" && grep -q "name=\"season\" checked=\"\" value=\"2\"" <<<"$1" && grep -q "data-testid=\"audio-choice\"" <<<"$1"' _ "$rdet"
check "… and can be asked for" bash -c '[[ $1 == "303 "*"/details/tv/45857?req=requested" ]]' _ "$(ask "$jar" -d type=tv -d id=45857 -d season=1 --data-urlencode 'back=/details/tv/45857')"
check "… then search says Requested" grep -q 'data-status="requested"' <<<"$(card "$(body '/?m=anime&q=reborn')" tv:45857)"
check "an id Seerr has never heard of is a 404" test "$(status /details/tv/999999)" = 404
seerr=no start "$tmp/audio/hub/hub.json"
check "no Seerr key: Reborn is listed, without a link or a reason" bash -c 'grep -q "Katekyo" <<<"$1" && ! grep -q "<a \|no-request" <<<"$1"' _ "$(card "$(body '/?m=anime&q=reborn')" tv:tvdb:80975)"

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
