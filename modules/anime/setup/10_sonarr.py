"""Sonarr's side of anime (T-026): the anime folder, the tag, and a profile
per audio choice. Safe to run again: it adds what's missing and leaves alone
what the owner changed. Shows already in Sonarr are never moved."""
import animekit as ak
from corner import setupkit as kit

base = kit.local_url(kit.setting("port", "series")) + "/api/v3"
key = kit.setting("api_key", "series")
if not key:
    kit.fail("no Sonarr API key: run corner up again (it makes one)")


def api(method, path, body=None):
    return kit.request(method, base + path, body, {"X-Api-Key": key})


kit.wait_until(lambda: api("GET", "/system/status"), "Sonarr")

if not any(r["path"].rstrip("/") == ak.ROOT for r in api("GET", "/rootfolder")):
    api("POST", "/rootfolder", {"path": ak.ROOT})
    kit.say(f"root folder {ak.ROOT} added")

if not any(t["label"].lower() == ak.TAG for t in api("GET", "/tag")):
    api("POST", "/tag", {"label": ak.TAG})
    kit.say(f"tag {ak.TAG} added")

have = {f["name"] for f in api("GET", "/customformat")}
for name in ak.FORMATS:
    if name not in have:
        api("POST", "/customformat", ak.custom_format(name))
        kit.say(f"custom format '{name}' added")

# After the formats: Sonarr then lists them in every profile.
profiles = {p["name"]: p for p in api("GET", "/qualityprofile")}
want = ak.QUALITY[kit.setting("quality", "series") or "1080p"]
if want not in profiles:
    kit.fail(f"Sonarr has no '{want}' quality profile: was it renamed or deleted? "
             "Add it back in Sonarr (Settings > Profiles), then run corner up")
for name, scores, minimum in ak.PROFILES.values():
    if name not in profiles:
        api("POST", "/qualityprofile", ak.new_profile(profiles[want], name, scores, minimum))
        kit.say(f"quality profile '{name}' added")
    elif ak.rescore(profiles[name], scores):
        api("PUT", f"/qualityprofile/{profiles[name]['id']}", profiles[name])
        kit.say(f"quality profile '{name}': audio scores put back")

audio = kit.setting("audio") or "any"
kit.done(f"Sonarr ready for anime: {ak.ROOT}, new requests use "
         + (want if audio == "any" else ak.PROFILES[audio][0]))
