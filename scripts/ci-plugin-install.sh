#!/usr/bin/env bash
# CI for plugin installs (T-015, D-019): install the example plugin into a
# throwaway site with Docker Compose's real `config`, render, and check
# hub.json; then make sure each kind of unsafe plugin is refused, with its reason.
# Needs Docker Compose >= 2.20. Run from anywhere: bash scripts/ci-plugin-install.sh
set -euo pipefail
cd "$(dirname "$0")/.."

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
fail=0
example=sites/examples/modules/example-plugin

new_site() {
  rm -rf "$tmp/data" && mkdir -p "$tmp/data"
  printf '[site]\nname = "CI plugin site"\ndata_dir = "%s"\ncompose_project = "corner-ci"\n' "$tmp/data" > "$tmp/data/site.toml"
}

echo "== install the example plugin"
new_site
cli/bin/corner module install "$example" --enable --site "$tmp/data/site.toml"
cli/bin/corner check --site "$tmp/data/site.toml"
cli/bin/corner render --site "$tmp/data/site.toml"
docker compose --env-file "$tmp/data/corner.env" -f "$tmp/data/compose.generated.yml" config --format json > "$tmp/config.json"
cli/bin/corner module check example-plugin --site "$tmp/data/site.toml"

python3 - "$tmp" <<'PY' || fail=1
import json, sys
tmp = sys.argv[1]
hub = {m["id"]: m for m in json.load(open(f"{tmp}/data/hub/hub.json"))["modules"]}
config = json.load(open(f"{tmp}/config.json"))
ok = True
def check(cond, message):
    global ok
    print(("ok:   " if cond else "FAIL: ") + message)
    ok &= bool(cond)
part = hub.get("example-plugin", {}).get("hub") or {}
check(part.get("mode") == "service", f"hub.json marks example-plugin as a service module ({part.get('mode')!r})")
check(part.get("url") == "http://example-plugin:8080", f"hub.json has its url ({part.get('url')!r})")
check([p["id"] for p in part.get("panels", [])] == ["main"], "hub.json lists its panel")
svc = config["services"].get("example-plugin", {})
check(svc.get("environment", {}).get("GREETING") == "Hello from a plugin", "its default setting reaches the container")
check(any(v.get("source", "").endswith("/modules/example-plugin/app") and v.get("read_only")
          for v in svc.get("volumes", [])), "its app folder is mounted read-only from the installed copy")
sys.exit(0 if ok else 1)
PY

echo "== unsafe plugins are refused"
# name | python that edits compose.yml text (variable t) | expected reason
cases=(
  "privileged|t = t.replace('    read_only: true\n', '    read_only: true\n    privileged: true\n')|'privileged' isn't allowed"
  "docker socket|t = t.replace('      - ./app:/app:ro\n', '      - ./app:/app:ro\n      - /var/run/docker.sock:/var/run/docker.sock\n')|Docker socket"
  "build|t = t.replace('    read_only: true\n', '    read_only: true\n    build: .\n')|'build' isn't allowed"
  "writable app folder|t = t.replace('./app:/app:ro', './app:/app')|must be read-only"
  "host folder|t = t.replace('      - ./app:/app:ro\n', '      - ./app:/app:ro\n      - /etc:/host-etc:ro\n')|is outside the module's folder"
  "undeclared port|t = t.replace('    expose:\n', '    ports: [\"8099:8080\"]\n    expose:\n')|publishes port 8099"
  "other module's secret|t = t.replace('      SITE_NAME:', '      STOLEN: \${CORNER_TV_SAMSUNG__PASSWORD}\n      SITE_NAME:')|CORNER_TV_SAMSUNG__PASSWORD"
  "env_file in flow style|t = t.replace('    expose:\n', '    \"env_file\": [./app/server.py]\n    expose:\n')|uses 'env_file'"
  "bare env entry|t = t.replace('      SITE_NAME:', '      CORNER_TV_SAMSUNG__TOKEN:\n      SITE_NAME:')|has no value"
  "escaped variable|t = t.replace('      SITE_NAME:', '      X: \"\\\\u0024{CORNER_JELLYFIN__API_KEY}\"\n      SITE_NAME:')|CORNER_JELLYFIN__API_KEY"
  "network alias|t = t.replace('    expose:\n', '    networks: {default: {aliases: [hub]}}\n    expose:\n')|network settings (aliases)"
  "service named hub|t = t + '  hub:\n    image: x\n    profiles: [\"example-plugin\"]\n'|service name 'hub'"
  "host network|t = t.replace('    read_only: true\n', '    read_only: true\n    network_mode: host\n')|'network_mode' isn't allowed"
)
for case in "${cases[@]}"; do
  IFS='|' read -r name edit reason <<< "$case"
  new_site
  rm -rf "$tmp/src" && mkdir -p "$tmp/src" && cp -r "$example" "$tmp/src/"
  python3 - "$tmp/src/example-plugin/compose.yml" "$edit" <<'PY'
import sys
path, edit = sys.argv[1], sys.argv[2]
t = open(path).read()
before = t
exec(edit)
assert t != before, "the test edit changed nothing"
open(path, "w").write(t)
PY
  if out=$(cli/bin/corner module install "$tmp/src/example-plugin" --site "$tmp/data/site.toml" 2>&1); then
    echo "FAIL: $name: installed, should have been refused"; fail=1
  elif grep -qF -- "$reason" <<< "$out"; then
    echo "ok:   $name refused ($reason)"
  else
    echo "FAIL: $name refused for another reason:"; echo "$out"; fail=1
  fi
  if [ -e "$tmp/data/modules/example-plugin" ]; then echo "FAIL: $name left an installed copy"; fail=1; fi
done

exit "$fail"
