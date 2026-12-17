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
hub_port=18081 jellyfin_port=18096 homepage_port=13000 kuma_port=13001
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

for p in $hub_port $jellyfin_port $homepage_port $kuma_port 18090; do
  if curl -s -o /dev/null "http://127.0.0.1:$p/"; then echo "port $p is already in use"; exit 1; fi
done

mkdir -p "$data" "$tmp/media/tv" "$tmp/modules"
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

[modules.example-web]   # a built-in example module with media folders ([storage], T-021)
web.port = 18090
EOF

echo "== install the example plugin, then corner up"
cli/bin/corner module install sites/examples/modules/example-plugin --enable --site "$data/site.toml" >/dev/null
cli/bin/corner up --site "$data/site.toml" --timeout 300

echo "== core services answer"
check "hub /api/health → 200" test "$(code "http://127.0.0.1:$hub_port/api/health")" = 200
check "hub health lists the plugin" grep -q '"services":\[{"id":"example-plugin"' <<<"$(curl -s "http://127.0.0.1:$hub_port/api/health")"
check "hub reaches the plugin by service name (/m/example-plugin/panel → 200)" test "$(code "http://127.0.0.1:$hub_port/m/example-plugin/panel")" = 200
check "hub home frames the plugin" grep -q 'src="/m/example-plugin/panel"' <<<"$(curl -s "http://127.0.0.1:$hub_port/")"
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

echo "== storage (T-021)"
check "corner up made example-web's media folders" test -d "$tmp/media/web" -a -d "$tmp/media/downloads/web"
check "media folders belong to this user" test "$(stat -c %u "$tmp/media/downloads/web")" = "$(id -u)"
check "corner doctor passes" cli/bin/corner doctor --site "$data/site.toml"
check "example-web serves" test "$(code "http://127.0.0.1:18090/")" != 000

echo "== what the hub container sees"
hub_ls=$(docker compose -p "$project" exec -T hub ls -A /data)
check "hub's /data holds only hub.json (no .env, T-017)" test "$hub_ls" = "hub.json"
check "hub can't write its root filesystem" bash -c '! docker compose -p "$1" exec -T hub touch /app/x 2>/dev/null' _ "$project"
check "hub can't write /data" bash -c '! docker compose -p "$1" exec -T hub touch /data/x 2>/dev/null' _ "$project"
check "app folders were made by corner up, owned by this user" test "$(stat -c %u "$data/apps/jellyfin")" = "$(id -u)"
check "Uptime Kuma writes as this user" bash -c 'find "$1" -mindepth 1 ! -user "$(id -u)" | head -1 | grep -q . && exit 1 || exit 0' _ "$data/apps/uptime-kuma"

echo "== corner up again changes nothing"
check "second corner up succeeds (its own ports aren't 'in use')" cli/bin/corner up --site "$data/site.toml" --timeout 120

echo "== corner down"
cli/bin/corner down --site "$data/site.toml" >/dev/null
check "no container left in the project" test -z "$(docker ps -aq --filter "label=com.docker.compose.project=$project")"
check "data stays after down" test -d "$data/apps/jellyfin"

exit "$fail"
