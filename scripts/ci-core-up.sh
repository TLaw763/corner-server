#!/usr/bin/env bash
# Core services check (T-020): start a throwaway install with `corner up`, as
# brook would, and check every core service, the hub's view of a plugin by
# service name, and what the hub container can see. Starts real containers:
# CI only (or a test machine), never on an install's own data.
#
#   bash scripts/ci-core-up.sh [HUB_IMAGE:TAG]
#
# The hub image must exist locally (CI builds it first; default corner-hub:ci).
# Needs Docker with Compose >= 2.20.
set -euo pipefail
cd "$(dirname "$0")/.."

image=${1:-corner-hub:ci}
tmp=$(mktemp -d)
data=$tmp/data
project=corner-ci-core-$$
hub_port=18081 jellyfin_port=18096 homepage_port=13000 kuma_port=13001 sonarr_port=18989 radarr_port=17878
qbit_port=18080 peer_port=16881 prowlarr_port=19696 seerr_port=15055
fail=0

cleanup() {
  if [[ -f $data/compose.generated.yml ]]; then cli/bin/corner down --site "$data/site.toml" >/dev/null 2>&1 || true; fi
  # Apps write as this user (PUID/user:); anything else left is removed by a throwaway container.
  rm -rf "$tmp" 2>/dev/null || docker run --rm -v "$tmp:/x" public.ecr.aws/docker/library/busybox:stable rm -rf /x/data /x/media >/dev/null 2>&1 || true
  rm -rf "$tmp" 2>/dev/null || true
}
trap cleanup EXIT

check() {  # check <message> <command…>
  local msg=$1; shift
  if "$@"; then echo "ok:   $msg"; else echo "FAIL: $msg"; fail=1; fi
}
code() { curl -s -o /dev/null -w '%{http_code}' "$@"; }

for p in $hub_port $jellyfin_port $homepage_port $kuma_port $sonarr_port $radarr_port $qbit_port $prowlarr_port $seerr_port 18090; do
  if curl -s -o /dev/null "http://127.0.0.1:$p/"; then echo "port $p is already in use"; exit 1; fi
done

mkdir -p "$data" "$tmp/media" "$tmp/modules"   # media/tv, media/movies: corner up makes them
# Only example-web as a checkout module: example-plugin must stay an *installed* plugin
# (install refuses an id the checkout already has).
cp -r sites/examples/modules/example-web "$tmp/modules/"
cat > "$data/site.toml" <<EOF
[site]
name = "CI core"
data_dir = "$data"
compose_project = "$project"
module_paths = ["$tmp/modules"]

[core]
hub_image = "${image%:*}"
hub_tag = "${image##*:}"
hub_port = $hub_port
jellyfin_port = $jellyfin_port
homepage_port = $homepage_port
kuma_port = $kuma_port
media_dir = "$tmp/media"
min_free_gb = 1      # CI runners have little disk; the defaults (10 / 60) are for real installs
warn_free_gb = 1
backup_nightly = false   # no timer left behind on a test machine; ci-backup-drill.py covers it

[modules.example-web]   # a built-in example module with media folders ([storage], T-021)
web.port = 18090

[modules.series]        # Sonarr (T-024): set up by its [[setup]] steps
port = $sonarr_port

[modules.movies]        # Radarr (T-024), the same way
port = $radarr_port

[modules.anime]         # anime apart from other shows (T-026)
audio = "dub"

[modules.downloads]     # qBittorrent, Prowlarr, FlareSolverr (T-025)
qbit_port = $qbit_port
peer_port = $peer_port
prowlarr_port = $prowlarr_port
seerr_port = $seerr_port
indexers = ["corner CI test indexer"]   # D-027: test-only, scripts/fixtures/prowlarr-corner-ci.yml
cloudflare_indexers = ["corner-ci"]     # the same one by its other name: counted once, through FlareSolverr
EOF
# The test indexer's definition, where Prowlarr reads its custom ones at start.
mkdir -p "$data/apps/downloads/prowlarr/Definitions/Custom"
cp scripts/fixtures/prowlarr-corner-ci.yml "$data/apps/downloads/prowlarr/Definitions/Custom/corner-ci.yml"

echo "== install the example plugin, then corner up"
cli/bin/corner module install sites/examples/modules/example-plugin --enable --site "$data/site.toml" >/dev/null
up_out=$(cli/bin/corner up --site "$data/site.toml" --timeout 300) || { echo "$up_out"; exit 1; }
echo "$up_out"

echo "== core services answer"
check "hub /api/health → 200" test "$(code "http://127.0.0.1:$hub_port/api/health")" = 200
check "hub health lists the plugin" grep -q '"services":\[{"id":"example-plugin"' <<<"$(curl -s "http://127.0.0.1:$hub_port/api/health")"
check "hub reaches the plugin by service name (/m/example-plugin/panel → 200)" test "$(code "http://127.0.0.1:$hub_port/m/example-plugin/panel")" = 200
# 200 with "Healthy" or "Degraded" (ASP.NET health checks; a fresh, unconfigured Jellyfin may say Degraded).
# Docker can call it healthy while /health still says "loading" (seen in CI): wait up to 60 s.
for _ in $(seq 1 30); do
  if [ "$(code "http://127.0.0.1:$jellyfin_port/health")" = 200 ]; then break; fi
  sleep 2
done
jelly_body=$(curl -s "http://127.0.0.1:$jellyfin_port/health")
check "Jellyfin /health → 200 (says: $jelly_body)" test "$(code "http://127.0.0.1:$jellyfin_port/health")" = 200
check "Homepage answers on localhost (allowed host)" test "$(code "http://localhost:$homepage_port/")" = 200
check "Homepage shows the generated tile" grep -q 'Jellyfin' "$data/homepage/services.yaml"
check "Uptime Kuma answers" bash -c '[[ $(curl -s -o /dev/null -w "%{http_code}" "$1") =~ ^(200|302)$ ]]' _ "http://127.0.0.1:$kuma_port/"
check "corner status: all running" cli/bin/corner status --site "$data/site.toml"

echo "== Uptime Kuma set up by corner up, no screens (T-033)"
check "Kuma uses SQLite without asking (kuma.db made)" test -f "$data/apps/uptime-kuma/kuma.db"
check "corner made Kuma's login and kept it in .env" grep -q "^CORNER_CORE__KUMA_PASSWORD='" "$data/.env"
check ".env is still owner-only" test "$(stat -c %a "$data/.env")" = 600
check "the saved login signs in to Kuma (corner logins kuma --check)" bash -c 'cli/bin/corner logins kuma --check --site "$1" >/dev/null' _ "$data/site.toml"
kuma_pw_before=$(grep '^CORNER_CORE__KUMA_PASSWORD=' "$data/.env")

echo "== sign in with a Jellyfin account (T-022)"
jf=http://127.0.0.1:$jellyfin_port
hub=http://127.0.0.1:$hub_port
jar=$tmp/cookies
check "before Jellyfin's wizard, the sign-in page says to finish it" grep -q 'data-testid="jellyfin-setup-needed"' <<<"$(curl -s "$hub/login")"
# Jellyfin's first-run wizard through its API, as a person would in the browser.
wizard() {
  curl -sf -X POST "$jf/Startup/Configuration" -H 'Content-Type: application/json' \
    -d '{"UICulture":"en-US","MetadataCountryCode":"US","PreferredMetadataLanguage":"en"}' >/dev/null &&
  curl -sf "$jf/Startup/User" >/dev/null &&
  curl -sf -X POST "$jf/Startup/User" -H 'Content-Type: application/json' -d '{"Name":"ci","Password":"ci-pass"}' >/dev/null &&
  curl -sf -X POST "$jf/Startup/Complete" >/dev/null
}
done_wizard=no
for _ in $(seq 1 15); do
  if wizard; then done_wizard=yes; break; fi
  sleep 2
done
check "Jellyfin's setup wizard done through its API" test "$done_wizard" = yes

echo "== corner's Jellyfin API key (D-024, T-024)"
check "no key yet: corner logins jellyfin says how to make one" bash -c 'out=$(cli/bin/corner logins jellyfin --site "$1"); [ $? = 1 ] && grep -q "corner logins set jellyfin" <<<"$out"' _ "$data/site.toml"
# `corner logins set jellyfin` asks in a terminal; CI calls the same code directly.
(cd cli && python3 -c 'import sys; from corner.jellyfin import set_login; from corner.site import load_site; set_login(load_site(sys.argv[1]), sys.argv[2], "ci", "ci-pass")' "$data/site.toml" "$jf") >/dev/null
check "the key is in .env, the password isn't" bash -c 'grep -q "^CORNER_CORE__JELLYFIN_API_KEY='"'"'[0-9a-f]\{32\}'"'"'$" "$1" && ! grep -q ci-pass "$1"' _ "$data/.env"
check "corner logins jellyfin --check: key works" bash -c 'cli/bin/corner logins jellyfin --check --site "$1" | grep -q "key works"' _ "$data/site.toml"
check "both logins check out together" cli/bin/corner logins --check --site "$data/site.toml"

echo "== Seerr's owner account (T-025 B, D-029)"
check "first corner up: Seerr waited for its owner account" grep -q "setup downloads/seerr: skipped: Seerr needs its owner account first: run once .corner logins set seerr." <<<"$up_out"
check "before it: corner logins seerr --check says to run logins set seerr" bash -c 'out=$(cli/bin/corner logins seerr --check --site "$1"); [ $? = 1 ] && grep -q "corner logins set seerr" <<<"$out"' _ "$data/site.toml"
# `corner logins set seerr` asks in a terminal; CI calls what it calls, with the CI admin.
seerr_owner() { (cd cli && python3 -c 'import sys; from corner import seerr; from corner.site import load_site; s = load_site(sys.argv[1]); print(seerr.set_owner(sys.argv[2], seerr.saved_key(s.data_dir), sys.argv[3], sys.argv[4], sys.argv[5]))' "$data/site.toml" "http://127.0.0.1:$seerr_port" "$jf" "$@"); }
# A Jellyfin user who isn't an admin: Seerr imports them; their requests wait (D-030).
jf_key=$(sed -n "s/^CORNER_CORE__JELLYFIN_API_KEY='\(.*\)'$/\1/p" "$data/.env")
curl -sf -X POST "$jf/Users/New" -H "Authorization: MediaBrowser Token=\"$jf_key\"" -H 'Content-Type: application/json' -d '{"Name":"ci-kid","Password":"ci-kid-pass"}' >/dev/null || { echo "FAIL: couldn't make the Jellyfin user ci-kid"; fail=1; }
seerr_refused() { ! seerr_owner "$@" >/dev/null 2>&1; }
check "a Jellyfin user who isn't an admin can't be Seerr's owner" seerr_refused ci-kid ci-kid-pass
check "the Jellyfin admin makes Seerr's owner account" test "$(seerr_owner ci ci-pass 2>&1)" = True
check "again: nothing to do" test "$(seerr_owner ci ci-pass 2>&1)" = False
check "corner logins seerr --check: owner account set, key works" bash -c 'cli/bin/corner logins seerr --check --site "$1" | grep -q "owner account set"' _ "$data/site.toml"
sign_in() { curl -s -c "$jar" -o /dev/null -w '%{http_code}' -H 'Content-Type: application/json' -d "{\"username\":\"$1\",\"password\":\"$2\"}" "$hub/api/auth/login"; }
check "hub without a session → sign-in page" grep -qi '^location: /login' <<<"$(curl -s -o /dev/null -D - "$hub/" | tr -d '\r')"
check "wrong Jellyfin password → 401" test "$(sign_in ci wrong)" = 401
check "Jellyfin admin signs in to the hub → 200" test "$(sign_in ci ci-pass)" = 200
check "hub knows them as an admin" grep -q '"name":"ci","isAdmin":true' <<<"$(curl -s -b "$jar" "$hub/api/auth/me")"
home=$(curl -s -b "$jar" "$hub/")
check "home shows who is signed in" grep -q 'data-testid="signed-in-as"' <<<"$home"
check "the dock lists the plugin" grep -q 'href="/?m=example-plugin"' <<<"$home"
check "the plugin's page frames its panel" grep -q 'src="/m/example-plugin/panel"' <<<"$(curl -s -b "$jar" "$hub/?m=example-plugin")"
admin=$(curl -s -b "$jar" "$hub/admin")
check "admin page: the plugin is a plugin, the core is on (T-023)" bash -c 'grep -q "data-module=\"example-plugin\" data-state=\"plugin\"" <<<"$1" && grep -q "data-module=\"core\" data-state=\"on\"" <<<"$1"' _ "$admin"
check "admin page: the image's own version, not dev" bash -c 'grep -q "data-testid=\"admin-image\">" <<<"$1" && ! grep -q "data-testid=\"admin-image\">dev<" <<<"$1"' _ "$admin"
check "admin page: the server's name" grep -q "data-testid=\"admin-hostname\"><code>$(hostname -s)<!-- -->.local</code>" <<<"$admin"
check "the plugin is told who is signed in" grep -q '"x-corner-user":' <<<"$(curl -s -b "$jar" "$hub/api/m/example-plugin/headers")"
check "hub's state folder belongs to this user" test "$(stat -c %u "$data/apps/hub/hub.db")" = "$(id -u)"
check "session key is owner-only" test "$(stat -c %a "$data/apps/hub/session.key")" = 600
docker compose -p "$project" restart hub >/dev/null 2>&1
for _ in $(seq 1 30); do
  if [ "$(code "$hub/api/health")" = 200 ]; then break; fi
  sleep 1
done
check "session survives a hub restart" test "$(curl -s -b "$jar" -o /dev/null -w '%{http_code}' "$hub/api/auth/me")" = 200

echo "== storage (T-021)"
check "corner up made example-web's media folders" test -d "$tmp/media/web" -a -d "$tmp/media/downloads/web"
check "media folders belong to this user" test "$(stat -c %u "$tmp/media/downloads/web")" = "$(id -u)"
check "corner doctor passes" cli/bin/corner doctor --site "$data/site.toml"
check "example-web serves" test "$(code "http://127.0.0.1:18090/")" != 000

echo "== what the hub container sees"
hub_ls=$(docker compose -p "$project" exec -T hub ls -A /data)
check "hub's /data holds only hub.json and backups.json (no .env, T-017)" test "$(sort <<<"$hub_ls" | xargs)" = "backups.json hub.json"
check "hub's /state holds only its own files" test "$(docker compose -p "$project" exec -T hub ls -A /state | grep -v -E '^(hub\.db(-wal|-shm)?|session\.key)$' | wc -l)" = 0
check "hub can't write its root filesystem" bash -c '! docker compose -p "$1" exec -T hub touch /app/x 2>/dev/null' _ "$project"
check "hub can't write /data" bash -c '! docker compose -p "$1" exec -T hub touch /data/x 2>/dev/null' _ "$project"
check "app folders were made by corner up, owned by this user" test "$(stat -c %u "$data/apps/jellyfin")" = "$(id -u)"
check "Uptime Kuma writes as this user" bash -c 'find "$1" -mindepth 1 ! -user "$(id -u)" | head -1 | grep -q . && exit 1 || exit 0' _ "$data/apps/uptime-kuma"

echo "== corner up again changes nothing"
up2_out=$(cli/bin/corner up --site "$data/site.toml" --timeout 120) && up2=0 || up2=$?
check "second corner up succeeds (its own ports aren't 'in use')" test "$up2" = 0
[[ $up2 = 0 ]] || echo "$up2_out"
check "… and keeps Kuma's login as it was" test "$(grep '^CORNER_CORE__KUMA_PASSWORD=' "$data/.env")" = "$kuma_pw_before"

echo "== series: Sonarr set up by its setup steps (T-024)"
check "first corner up: Sonarr set up" grep -q "setup series/sonarr: Sonarr ready" <<<"$up_out"
check "first corner up: Jellyfin part waited for the key" grep -q "setup series/jellyfin: skipped: needs a Jellyfin API key" <<<"$up_out"
check "corner made Sonarr's API key and kept it in .env" grep -q "^CORNER_SERIES__API_KEY='[0-9a-f]\{32\}'$" "$data/.env"
check "corner up made the tv folder, as this user" test "$(stat -c %u "$tmp/media/tv")" = "$(id -u)"
check "second corner up: Jellyfin part done" grep -q "setup series/jellyfin: Jellyfin: 'Shows' library" <<<"$up2_out"
# Sonarr's and Jellyfin's state, through their APIs (keys read from .env by the script).
python3 -I scripts/ci-check-arr.py series "$data/.env" "$sonarr_port" "$jellyfin_port" || fail=1

echo "== movies: Radarr set up by its setup steps (T-024)"
check "first corner up: Radarr set up" grep -q "setup movies/radarr: Radarr ready" <<<"$up_out"
check "first corner up: Jellyfin part waited for the key" grep -q "setup movies/jellyfin: skipped: needs a Jellyfin API key" <<<"$up_out"
check "corner made Radarr's API key and kept it in .env" grep -q "^CORNER_MOVIES__API_KEY='[0-9a-f]\{32\}'$" "$data/.env"
check "corner up made the movies folder, as this user" test "$(stat -c %u "$tmp/media/movies")" = "$(id -u)"
check "second corner up: Jellyfin part done" grep -q "setup movies/jellyfin: Jellyfin: 'Movies' library" <<<"$up2_out"
python3 -I scripts/ci-check-arr.py movies "$data/.env" "$radarr_port" "$jellyfin_port" || fail=1

echo "== downloads: qBittorrent, Prowlarr, FlareSolverr set up by its setup steps (T-025)"
check "first corner up: qBittorrent's password written before it started" grep -q "setup downloads/qbit-password: qBittorrent's settings made with corner's password" <<<"$up_out"
check "first corner up: qBittorrent set up" grep -q "setup downloads/qbittorrent: qBittorrent ready" <<<"$up_out"
check "first corner up: Sonarr and Radarr download through qBittorrent" grep -q "setup downloads/download-client: Sonarr and Radarr download through qBittorrent" <<<"$up_out"
check "first corner up: the site's indexer added in Prowlarr" grep -q "indexer corner CI test indexer added (through FlareSolverr)" <<<"$up_out"
check "first corner up: Prowlarr set up" grep -q "setup downloads/prowlarr: Prowlarr ready: Sonarr and Radarr synced, 1 indexers" <<<"$up_out"
check "second corner up: every downloads step done, nothing changed" bash -c 'grep -q "setup downloads/qbit-password: qBittorrent has corner.s password" <<<"$1" && grep -q "setup downloads/prowlarr: Prowlarr ready" <<<"$1" && ! grep -qE "^  (indexer |category |qBittorrent settings set|FlareSolverr|(Sonarr|Radarr)( downloads through| gets|.s qBittorrent| in Prowlarr| imports| handles))" <<<"$1"' _ "$up2_out"
check "corner up made downloads/tv and downloads/movies, as this user" test "$(stat -c %u "$tmp/media/downloads/tv")" = "$(id -u)" -a -d "$tmp/media/downloads/movies"
check "qBittorrent's settings hold no plain password" bash -c 'pw=$(sed -n "s/^CORNER_DOWNLOADS__QBIT_PASSWORD='"'"'\(.*\)'"'"'$/\1/p" "$1"); [ -n "$pw" ] && ! grep -rqF "$pw" "$2"' _ "$data/.env" "$data/apps/downloads/qbittorrent"
python3 -I scripts/ci-check-downloads.py "$data/.env" "$qbit_port" "$prowlarr_port" "$sonarr_port" "$radarr_port" || fail=1
check "second corner up: Seerr set up" grep -q "setup downloads/seerr: Seerr ready: requests go to Sonarr and Radarr; 2 users" <<<"$up2_out"
check "second corner up: ci-kid imported, requests wait for an admin" grep -q "Seerr user ci-kid (requests wait for an admin)" <<<"$up2_out"
# An existing Seerr server that differs is updated, not only made (brook, 2026-12-21).
python3 -I -c 'import json,sys,urllib.request as u
base, key = f"http://127.0.0.1:{sys.argv[1]}/api/v1/settings/sonarr", {"X-Api-Key": sys.argv[2], "Content-Type": "application/json"}
s = json.load(u.urlopen(u.Request(base, headers=key)))[0]
sid = s.pop("id"); s.update(activeAnimeDirectory="/data/media/tv", animeTags=[])
u.urlopen(u.Request(f"{base}/{sid}", method="PUT", headers=key, data=json.dumps(s).encode()))' "$seerr_port" "$(sed -n "s/^CORNER_DOWNLOADS__SEERR_API_KEY='\(.*\)'$/\1/p" "$data/.env")"
upfix_out=$(cli/bin/corner up --site "$data/site.toml" --timeout 120) || { echo "$upfix_out"; fail=1; }
check "Seerr's Sonarr server changed by hand: corner up sets it back" grep -q "Seerr's Sonarr server set back to corner's settings" <<<"$upfix_out"
up3_out=$(cli/bin/corner up --site "$data/site.toml" --timeout 120) || { echo "$up3_out"; fail=1; }
check "third corner up: Seerr unchanged" bash -c 'grep -q "setup downloads/seerr: Seerr ready" <<<"$1" && ! grep -qE "^  (Seerr(.s | links| uses| sends| user)|new Seerr)" <<<"$1"' _ "$up3_out"
python3 -I scripts/ci-check-seerr.py "$data/.env" "$seerr_port" "$sonarr_port" "$radarr_port" || fail=1

echo "== anime: set up on Sonarr, Jellyfin and Seerr (T-026)"
check "first corner up: Sonarr ready for anime" grep -q "setup anime/sonarr: Sonarr ready for anime: /data/media/anime, new requests use Anime - English Dub" <<<"$up_out"
check "second corner up: Jellyfin part done" grep -q "setup anime/jellyfin: Jellyfin: 'Anime' library" <<<"$up2_out"
check "second corner up: nothing added in Sonarr again" bash -c '! grep -qE "^  (root folder|tag anime|custom format|quality profile)" <<<"$1"' _ "$up2_out"
check "corner up made anime and downloads/anime, as this user" test "$(stat -c %u "$tmp/media/downloads/anime")" = "$(id -u)" -a -d "$tmp/media/anime"
python3 -I scripts/ci-check-anime.py "$data/.env" "$sonarr_port" "$jellyfin_port" "$seerr_port" || fail=1

echo "== series and movies in the hub (T-024 D)"
# The second corner up gave the hub its Jellyfin key (made in between), so
# these go hub → jellyfin / sonarr / radarr by service name with real keys.
check "the Shows library answers (empty)" grep -q '"kind":"series","items":\[\]' <<<"$(curl -s -b "$jar" "$hub/api/library/series")"
check "the Anime library answers (empty)" grep -q '"kind":"anime","items":\[\]' <<<"$(curl -s -b "$jar" "$hub/api/library/anime")"
check "the Movies library answers (empty)" grep -q '"kind":"movies","items":\[\]' <<<"$(curl -s -b "$jar" "$hub/api/library/movies")"
series_page=$(curl -s -b "$jar" "$hub/?m=series")
check "the Series panel: an empty library and a search box" bash -c 'grep -q "data-testid=\"library-empty\"" <<<"$1" && grep -q "data-testid=\"search-series\"" <<<"$1"' _ "$series_page"
# A lookup needs Sonarr's and Radarr's metadata servers; a refused key would
# say "no working … key" whatever the internet does.
search_out=$(curl -s -b "$jar" "$hub/api/search?q=severance")
check "search reaches Sonarr and Radarr with their keys" bash -c 'grep -q "\"q\":\"severance\"" <<<"$1" && ! grep -q "no working" <<<"$1"' _ "$search_out"

echo "== requests and downloads in the hub (T-025 C)"
# hub → seerr / sonarr / radarr by service name, with the keys corner made.
# ci-check-seerr.py already asked for Dune (as ci) and Severance season 1.
check "/api/activity reaches Sonarr and Radarr" bash -c 'grep -q "\"downloading\":\[" <<<"$1" && grep -q "\"problems\":\[\]" <<<"$1"' _ "$(curl -s -b "$jar" "$hub/api/activity")"
check "the Downloads dock item answers" grep -q 'data-module="downloads" data-panel="queue"' <<<"$(curl -s -b "$jar" "$hub/?m=downloads")"
req_out=$(curl -s -b "$jar" -H "Origin: $hub" -H 'Content-Type: application/json' -d '{"type":"tv","id":95396,"seasons":[2]}' "$hub/api/request")
check "the hub asks Seerr for Severance season 2 as ci (an admin: approved)" grep -q '"ok":true,"status":{"kind":"requested"' <<<"$req_out"
grep -q '"ok":true' <<<"$req_out" || echo "  the hub answered: $req_out"
check "… Seerr has it, from ci" python3 -I -c 'import json,sys,urllib.request as u
r=json.load(u.urlopen(u.Request(f"http://127.0.0.1:{sys.argv[1]}/api/v1/request?take=50", headers={"X-Api-Key": sys.argv[2]})))
sys.exit(0 if any(x["media"]["tmdbId"]==95396 and [s["seasonNumber"] for s in x["seasons"]]==[2] and x["requestedBy"]["jellyfinUsername"]=="ci" for x in r["results"]) else 1)' "$seerr_port" "$(sed -n "s/^CORNER_DOWNLOADS__SEERR_API_KEY='\(.*\)'$/\1/p" "$data/.env")"

echo "== anime audio through the hub (T-039)"
# ci-check-anime.py left Frieren in Sonarr on the English dub (the site's usual).
python3 -I scripts/ci-check-audio.py "$data/.env" "$hub" "$seerr_port" "$sonarr_port" || fail=1

echo "== the download apps' sign-in, switched in the hub (T-046)"
sign_in_check() { python3 -I scripts/ci-check-sign-in.py "$1" "$data/.env" "$hub" "$sonarr_port" "$radarr_port" "$prowlarr_port" "$qbit_port" || fail=1; }
sign_in_check on
up4_out=$(cli/bin/corner up --site "$data/site.toml" --timeout 120) || { echo "$up4_out"; fail=1; }
check "corner up leaves the sign-in as the admin set it" bash -c '! grep -q "qBittorrent settings set\|asks for no login" <<<"$1"' _ "$up4_out"
# A restart reads the setting from the apps' own files again.
docker compose -p "$project" restart sonarr radarr prowlarr qbittorrent >/dev/null 2>&1
up5_out=$(cli/bin/corner up --site "$data/site.toml" --timeout 300) || { echo "$up5_out"; fail=1; }
sign_in_check kept
sign_in_check off

hub_json=$(docker compose -p "$project" exec -T hub cat /data/hub.json)
check "no key is in hub.json" bash -c 'for v in CORNER_CORE__JELLYFIN_API_KEY CORNER_SERIES__API_KEY CORNER_MOVIES__API_KEY CORNER_DOWNLOADS__QBIT_PASSWORD CORNER_DOWNLOADS__PROWLARR_API_KEY CORNER_DOWNLOADS__SEERR_API_KEY; do k=$(sed -n "s/^$v='"'"'\(.*\)'"'"'$/\1/p" "$1"); [ -n "$k" ] && ! grep -qF "$k" <<<"$2" || exit 1; done' _ "$data/.env" "$hub_json"

echo "== corner down"
cli/bin/corner down --site "$data/site.toml" >/dev/null
check "no container left in the project" test -z "$(docker ps -aq --filter "label=com.docker.compose.project=$project")"
check "data stays after down" test -d "$data/apps/jellyfin"

exit "$fail"
