#!/usr/bin/env bash
# CI layer 1 for the corner CLI (D-005): render every example site and let
# Docker Compose validate the result. Needs Docker Compose >= 2.20 (include).
# Run from anywhere: bash scripts/ci-render-examples.sh
set -euo pipefail
cd "$(dirname "$0")/.."

out_root=$(mktemp -d)
trap 'rm -rf "$out_root"' EXIT
fail=0

for site in sites/examples/*/site.toml; do
  name=$(basename "$(dirname "$site")")
  out="$out_root/$name"
  echo "== $name"
  cli/bin/corner render --site "$site" --out "$out"
  docker compose --env-file "$out/corner.env" -f "$out/compose.generated.yml" config --format json > "$out/config.json"
done

# Check what the containers would really get, from Compose's own JSON view.
# Compose writes a literal $ back as $$ in its output, so both spellings mean "kept".
python3 - "$out_root" <<'PY' || fail=1
import json, sys
root = sys.argv[1]
fail = False

def check(ok, message):
    global fail
    print(("ok:   " if ok else "FAIL: ") + message)
    fail |= not ok

def services(name):
    with open(f"{root}/{name}/config.json") as fh:
        return json.load(fh)["services"]

two = services("two-modules")
web, worker = two.get("example-web", {}), two.get("example-worker", {})
check(set(two) == {"example-web", "example-worker"}, f"two-modules runs both example services ({sorted(two)})")
name = web.get("environment", {}).get("SITE_NAME")
check(name in ("Sam's corner $HOME", "Sam's corner $$HOME"), f"site name with ' and $ survives unchanged ({name!r})")
greeting = web.get("environment", {}).get("GREETING")
check(greeting in ("Welcome $USER", "Welcome $$USER"), f"$ in a plain setting stays literal ({greeting!r})")
check(any(str(p.get("published")) == "8090" for p in web.get("ports", [])), "port setting reaches the compose file")
check(worker.get("environment", {}).get("FETCH_PATHS") == '["/","/status"]', "list setting arrives as JSON")
check(any(str(v.get("source", "")).endswith("sites/examples/two-modules/example-web") for v in web.get("volumes", [])), "CORNER_DATA reaches volume paths")

minimal = services("minimal")
check(set(minimal) == {"example-web"}, f"minimal runs only example-web, disabled worker left out ({sorted(minimal)})")
sys.exit(1 if fail else 0)
PY

exit "$fail"
