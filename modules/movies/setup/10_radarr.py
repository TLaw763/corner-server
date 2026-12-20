"""Radarr's settings, through its API (T-024). Safe to run again: it looks
before it changes anything, and leaves alone what the owner set by hand
(other root folders, profiles, formats)."""
from corner import setupkit as kit

ROOT = "/data/media/movies"   # <media_dir>/movies, the same path Jellyfin sees
PROFILES = {"1080p": "HD-1080p", "720p": "HD-720p"}
# Prefer x264 (Clarence, media-imac docs/11 §11.6): the TV box plays it directly
# and the server needn't transcode. x265 is still grabbed when it's all there is.
X264 = {
    "name": "x264",
    "includeCustomFormatWhenRenaming": False,
    "specifications": [{
        "name": "x264 or AVC",
        "implementation": "ReleaseTitleSpecification",
        "negate": False,
        "required": True,
        "fields": [{"name": "value", "value": r"\b(?:[xh][ ._-]?264|AVC)\b"}],
    }],
}
X264_SCORE = 100

base = kit.local_url(kit.setting("port")) + "/api/v3"
headers = {"X-Api-Key": kit.setting("api_key")}


def api(method, path, body=None):
    return kit.request(method, base + path, body, headers)


kit.wait_until(lambda: api("GET", "/system/status"), "Radarr")

if not any(r["path"].rstrip("/") == ROOT for r in api("GET", "/rootfolder")):
    api("POST", "/rootfolder", {"path": ROOT})
    kit.say(f"root folder {ROOT} added")

fmt = next((f for f in api("GET", "/customformat") if f["name"] == X264["name"]), None)
if fmt is None:
    fmt = api("POST", "/customformat", X264)
    kit.say("custom format x264 added")

want = PROFILES[kit.setting("quality") or "1080p"]
profile = next((p for p in api("GET", "/qualityprofile") if p["name"] == want), None)
if profile is None:
    kit.fail(f"Radarr has no '{want}' quality profile: was it renamed or deleted? "
             "Add it back in Radarr (Settings > Profiles), then run corner up")
items = profile["formatItems"]
item = next((i for i in items if i["format"] == fmt["id"]), None)
# Radarr adds every new format to every profile at score 0. Set ours only then
# (or when missing): a score the owner tuned by hand is kept. Radarr's stock
# HD-1080p allows Remux-1080p (20-40 GB files, Clarence removed it 2026-12-10):
# turned off in the same pass, so an owner who turns it back on keeps it.
if item is None or item["score"] == 0:
    if item is None:
        items.append({"format": fmt["id"], "name": fmt["name"], "score": X264_SCORE})
    else:
        item["score"] = X264_SCORE
    remux = [q for q in profile["items"]
             if q.get("quality") and q["allowed"] and q["quality"]["name"].startswith("Remux")]
    for q in remux:
        q["allowed"] = False
    api("PUT", f"/qualityprofile/{profile['id']}", profile)
    kit.say(f"{want}: x264 releases preferred (+{X264_SCORE})" + (", no Remux" if remux else ""))

kit.done(f"Radarr ready: movies in {ROOT}, quality {want}")
