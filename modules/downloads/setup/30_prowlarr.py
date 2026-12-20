"""Prowlarr: FlareSolverr, Sonarr and Radarr as apps, then the indexers the
install lists in site.toml (T-025, D-027). Safe to run again: it adds what's
missing and never removes an indexer, app or proxy the owner added."""
import json

import downloadkit as dk
from corner import setupkit as kit

base = kit.local_url(kit.setting("prowlarr_port")) + "/api/v1"
headers = {"X-Api-Key": kit.setting("prowlarr_api_key")}


def api(method, path, body=None, timeout=60):
    return kit.request(method, base + path, body, headers, timeout=timeout)


def setting_list(key):
    raw = kit.setting(key)
    try:
        value = json.loads(raw) if raw else []
    except ValueError:
        value = None
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        kit.fail(f"the {key} setting must be a list of names, like [\"Some Site\"]")
    return value


kit.wait_until(lambda: api("GET", "/system/status"), "Prowlarr")

# The tag that sends an indexer through FlareSolverr.
tag = next((t for t in api("GET", "/tag") if t["label"].lower() == dk.FLARE_TAG), None)
if tag is None:
    tag = api("POST", "/tag", {"label": dk.FLARE_TAG})
tag_id = tag["id"]

proxy = next((p for p in api("GET", "/indexerProxy") if p["implementation"] == "FlareSolverr"), None)
if proxy is None:
    proxy = next(p for p in api("GET", "/indexerProxy/schema") if p["implementation"] == "FlareSolverr")
    proxy.update(name="FlareSolverr", tags=[tag_id])
    dk.set_fields(proxy, {"host": dk.FLARESOLVERR_URL})
    api("POST", "/indexerProxy", proxy)   # Prowlarr tests it before saving
    kit.say("FlareSolverr added for indexers tagged flaresolverr")
elif tag_id not in proxy.get("tags", []) or dk.field_values(proxy).get("host") != dk.FLARESOLVERR_URL:
    proxy["tags"] = sorted(set(proxy.get("tags", [])) | {tag_id})
    dk.set_fields(proxy, {"host": dk.FLARESOLVERR_URL})
    api("PUT", f"/indexerProxy/{proxy['id']}", proxy)
    kit.say("FlareSolverr proxy updated")

# Sonarr and Radarr as apps, Full Sync: every indexer reaches them.
apps = api("GET", "/applications")
schema = None
synced = []
for module in dk.media_on():
    app, url, _ = dk.APPS[module]
    key = kit.setting("api_key", module)
    if not key:
        kit.fail(f"no {app} API key: run corner up again (it makes one)")
    ours = {"prowlarrUrl": dk.PROWLARR_URL, "baseUrl": url, "apiKey": key}
    existing = next((a for a in apps if a["implementation"] == app), None)
    if existing is None:
        schema = schema or api("GET", "/applications/schema")
        item = next(s for s in schema if s["implementation"] == app)
        item.update(name=app, syncLevel="fullSync", tags=[])
        dk.set_fields(item, ours)
        api("POST", "/applications", item)   # tested before saving
        kit.say(f"{app} gets Prowlarr's indexers")
    else:
        fields = dk.field_values(existing)
        works = existing.get("syncLevel") == "fullSync" and all(
            fields.get(k) == v for k, v in ours.items() if k != "apiKey")
        if works:
            try:
                api("POST", "/applications/test", existing)
            except kit.HttpError:
                works = False   # the saved key no longer works
        if not works:
            existing["syncLevel"] = "fullSync"
            dk.set_fields(existing, ours)
            api("PUT", f"/applications/{existing['id']}", existing)
            kit.say(f"{app} in Prowlarr updated to corner's settings")
    synced.append(app)

# The install's own indexers (D-027): added, never removed.
wanted, cloudflare = setting_list("indexers"), setting_list("cloudflare_indexers")
added, missed = [], []
if wanted or cloudflare:
    to_add, retag, problems = dk.pick_indexers(api("GET", "/indexer/schema"), api("GET", "/indexer"),
                                               wanted, cloudflare, tag_id)
    profile = (api("GET", "/appprofile") or [{"id": 1}])[0]["id"]
    for definition, through in to_add:
        definition.update(enable=True, appProfileId=profile, tags=[tag_id] if through else [])
        try:
            api("POST", "/indexer", definition, timeout=120)   # Prowlarr tries the site first
            added.append(definition["name"])
            kit.say(f"indexer {definition['name']} added" + (" (through FlareSolverr)" if through else ""))
        except (kit.HttpError, OSError) as err:   # the site said no, or took too long
            missed.append(definition["name"])
            kit.say(f"indexer {definition['name']} not added: {kit.plain(err)}")
    for indexer in retag:
        indexer["tags"] = sorted(set(indexer.get("tags") or []) | {tag_id})
        try:
            api("PUT", f"/indexer/{indexer['id']}", indexer, timeout=120)   # tested again on save
            kit.say(f"indexer {indexer['name']} now goes through FlareSolverr")
        except (kit.HttpError, OSError) as err:
            missed.append(indexer["name"])
            kit.say(f"indexer {indexer['name']} not moved to FlareSolverr: {kit.plain(err)}")
    if problems:
        kit.fail("; ".join(problems))

summary = f"Prowlarr ready: {' and '.join(synced) or 'no apps'} synced, {len(api('GET', '/indexer'))} indexers"
if missed:
    summary += f" ({', '.join(missed)} didn't answer: corner tries again at the next corner up)"
kit.done(summary)
