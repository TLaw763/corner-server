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

CORE = {"hub", "jellyfin", "homepage", "uptime-kuma"}   # core/compose.yml, always on (T-020)
two = services("two-modules")
web, worker = two.get("example-web", {}), two.get("example-worker", {})
check(set(two) == {"example-web", "example-worker"} | CORE, f"two-modules runs both example services and the core ({sorted(two)})")
name = web.get("environment", {}).get("SITE_NAME")
check(name in ("Sam's corner $HOME", "Sam's corner $$HOME"), f"site name with ' and $ survives unchanged ({name!r})")
greeting = web.get("environment", {}).get("GREETING")
check(greeting in ("Welcome $USER", "Welcome $$USER"), f"$ in a plain setting stays literal ({greeting!r})")
check(any(str(p.get("published")) == "8090" for p in web.get("ports", [])), "port setting reaches the compose file")
check(worker.get("environment", {}).get("FETCH_PATHS") == '["/","/status"]', "list setting arrives as JSON")
check(any(str(v.get("source", "")).endswith("sites/examples/two-modules/example-web") for v in web.get("volumes", [])), "CORNER_DATA reaches volume paths")

minimal = services("minimal")
check(set(minimal) == {"example-web"} | CORE, f"minimal runs example-web and the core, disabled worker left out ({sorted(minimal)})")

# The core as Compose sees it (T-020, T-017).
hub = two.get("hub", {})
check(hub.get("read_only") is True, "hub runs with a read-only root filesystem")
mounts = {v.get("target"): v for v in hub.get("volumes", [])}
check(set(mounts) == {"/data", "/state"} and mounts["/data"].get("read_only") is True and mounts["/data"]["source"].endswith("/hub"),
      f"hub mounts only the rendered hub/ folder read-only, plus its state ({sorted(mounts)})")
check(mounts.get("/state", {}).get("source", "").endswith("/apps/hub") and not mounts["/state"].get("read_only"),
      "hub's state is its own apps/hub folder, writable (T-022)")
check(str(hub.get("user", "")).count(":") == 1 and not str(hub.get("user")).startswith("0:"), f"hub runs as the install's user ({hub.get('user')!r})")
check((hub.get("environment") or {}).get("JELLYFIN_URL") == "http://jellyfin:8096", "hub reaches Jellyfin by service name")
check(hub.get("image", "").startswith("ghcr.io/tlaw763/corner-hub:"), f"hub image from GHCR ({hub.get('image')!r})")
check(any(str(p.get("published")) == "80" and p.get("target") == 3080 for p in hub.get("ports", [])), "hub on port 80")
images = {name: s.get("image", "") for name, s in two.items() if name in CORE}
check(all(not i.endswith(":latest") and ":" in i for i in images.values()), f"core images are pinned ({images})")
check(not any(i.startswith(("docker.io/", "louislam/", "library/")) for i in images.values()), "no core image from Docker Hub")
jelly = {v.get("target"): v for v in two.get("jellyfin", {}).get("volumes", [])}
check(jelly.get("/data/media", {}).get("read_only") is True, "Jellyfin reads media read-only")
check(not any("docker.sock" in str(v.get("source")) for s in two.values() for v in s.get("volumes", [])), "no Docker socket in any service")
sys.exit(1 if fail else 0)
PY

exit "$fail"
