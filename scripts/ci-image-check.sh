#!/usr/bin/env bash
# Check a built hub image (T-006): it starts as a non-root user, reads
# /data/hub.json and answers. Works with docker (CI) or podman (laptop).
#   bash scripts/ci-image-check.sh <image ref> [expected version]
#   CONTAINER=podman bash scripts/ci-image-check.sh localhost/corner-hub:local 0.1.0-local
set -euo pipefail
cd "$(dirname "$0")/.."

ref=${1:?usage: ci-image-check.sh <image ref> [expected version]}
want_version=${2:-}
engine=${CONTAINER:-docker}
port=3098
name=corner-hub-check-$$
tmp=$(mktemp -d)
cleanup() { "$engine" rm -f "$name" >/dev/null 2>&1 || true; rm -rf "$tmp"; }
trap cleanup EXIT
fail=0
check() {  # check <message> <command…>
  local msg=$1; shift
  if "$@"; then echo "ok:   $msg"; else echo "FAIL: $msg"; fail=1; fi
}

"$engine" pull -q "$ref" >/dev/null 2>&1 || "$engine" image inspect "$ref" >/dev/null   # local images can't be pulled

cli/bin/corner render --site sites/examples/two-modules/site.toml --out "$tmp/render" >/dev/null
# Mount a folder with hub.json only, as an install must (no .env or corner.env).
mkdir "$tmp/data" && cp "$tmp/render/hub/hub.json" "$tmp/data/" && chmod -R a+rX "$tmp/data"

mount_opts=ro
[[ $engine == podman ]] && mount_opts=ro,z   # SELinux hosts (Fedora) need the relabel
"$engine" run -d --name "$name" -p "127.0.0.1:$port:3080" -v "$tmp/data:/data:$mount_opts" "$ref" >/dev/null
for _ in $(seq 1 60); do
  [[ $(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$port/api/health") == 200 ]] && break
  sleep 0.5
done

health=$(curl -s "http://127.0.0.1:$port/api/health" || true)
check "health answers with the example's modules ($health)" grep -q '"modules":\["example-web"\]' <<<"$health"
# No Jellyfin here: the sign-in itself is checked by ci-hub-smoke.sh and ci-core-up.sh.
check "home sends a visitor to sign in (T-022)" grep -qi '^location: /login' <<<"$(curl -s -o /dev/null -D - "http://127.0.0.1:$port/" | tr -d '\r')"
check "sign-in page renders" grep -q 'data-testid="login-form"' <<<"$(curl -s "http://127.0.0.1:$port/login")"
check "module API needs a session" test "$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$port/api/m/example-web/ping")" = 401
check "the backdrop pictures ship in the image (T-023)" test "$(curl -s -o /dev/null -w '%{http_code} %{content_type}' "http://127.0.0.1:$port/backdrops/canyon/night.webp")" = "200 image/webp"
check "database made in /state at start" "$engine" exec "$name" test -s /state/hub.db -a -s /state/session.key
uid=$("$engine" exec "$name" id -u)
check "runs as a non-root user (uid $uid)" test "$uid" != 0
check "server code is read-only for that user" "$engine" exec "$name" sh -c '! test -w hub/server.js && ! touch hub/server.js 2>/dev/null'
if [[ -n $want_version ]]; then
  label=$("$engine" image inspect "$ref" --format '{{ index .Config.Labels "org.opencontainers.image.version" }}')
  check "image version label is $want_version ($label)" test "$label" = "$want_version"
fi
size=$("$engine" image inspect "$ref" --format '{{.Size}}')
echo "info: image size $((size / 1024 / 1024)) MB"

if (( fail )); then echo "--- container log"; "$engine" logs "$name" 2>&1 | tail -30; fi
exit "$fail"
