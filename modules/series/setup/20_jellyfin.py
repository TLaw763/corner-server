"""Jellyfin side of series (T-024): a Shows library on the tv folder, and
Sonarr telling Jellyfin to refresh when episodes arrive. Needs corner's
Jellyfin key (D-024); skipped with a note until it exists."""
from urllib.parse import urlencode

from corner import setupkit as kit

PATH = "/data/media/tv"      # same in both containers
LIBRARY = "Shows"
CONNECTION = "Jellyfin"

jf, key = kit.jellyfin()
jf_headers = kit.jellyfin_headers(key)

# Shows library, unless some library already covers the folder (even one the
# owner named differently).
folders = kit.request("GET", jf + "/Library/VirtualFolders", headers=jf_headers) or []
if not any(p.rstrip("/") == PATH for f in folders for p in f.get("Locations") or []):
    if any(f.get("Name") == LIBRARY for f in folders):
        kit.fail(f"Jellyfin already has a library called '{LIBRARY}' on other folders: "
                 f"add {PATH} to it in Jellyfin (Dashboard > Libraries), then run corner up")
    query = urlencode({"name": LIBRARY, "collectionType": "tvshows", "refreshLibrary": "true"})
    kit.request("POST", f"{jf}/Library/VirtualFolders?{query}",
                {"LibraryOptions": {"PathInfos": [{"Path": PATH}]}}, jf_headers)
    kit.say(f"Jellyfin library '{LIBRARY}' added on {PATH}")

# Sonarr -> Jellyfin: refresh the library on import, upgrade, rename, delete.
base = kit.local_url(kit.setting("port")) + "/api/v3"
headers = {"X-Api-Key": kit.setting("api_key")}
connection = {
    "name": CONNECTION,
    "implementation": "MediaBrowser",
    "configContract": "MediaBrowserSettings",
    "onDownload": True, "onUpgrade": True, "onImportComplete": True, "onRename": True,
    "onSeriesDelete": True, "onEpisodeFileDelete": True, "onEpisodeFileDeleteForUpgrade": True,
    "fields": [
        # Containers in one install share a network: Sonarr reaches Jellyfin by name.
        {"name": "host", "value": "jellyfin"},
        {"name": "port", "value": 8096},
        {"name": "useSsl", "value": False},
        {"name": "apiKey", "value": key},
        {"name": "notify", "value": False},
        {"name": "updateLibrary", "value": True},
    ],
    "tags": [],
}


def ours(n):
    """corner's connection: by name, or pointing at this install's Jellyfin.
    Another Emby/Jellyfin connection the owner made is left alone."""
    host = next((f.get("value") for f in n["fields"] if f["name"] == "host"), None)
    return n["implementation"] == "MediaBrowser" and (n["name"] == CONNECTION or host == "jellyfin")


existing = next((n for n in kit.request("GET", base + "/notification", headers=headers) if ours(n)), None)
if existing is None:
    kit.request("POST", base + "/notification", connection, headers)   # Sonarr tests it before saving
    kit.say("Sonarr tells Jellyfin about new episodes")
else:
    # Sonarr hides the saved key (********), so ask Sonarr to test the saved
    # connection instead: rewrite it only if it points elsewhere or fails.
    fields = {f["name"]: f.get("value") for f in existing["fields"]}
    works = fields.get("host") == "jellyfin"
    if works:
        try:
            kit.request("POST", base + "/notification/test", existing, headers)
        except kit.HttpError:
            works = False   # Sonarr's test failed: the key was deleted or changed
    if not works:
        connection["id"] = existing["id"]
        connection["name"] = existing["name"]
        kit.request("PUT", f"{base}/notification/{existing['id']}", connection, headers)
        kit.say("Sonarr's Jellyfin connection updated to corner's key")

kit.done(f"Jellyfin: '{LIBRARY}' library, refreshed by Sonarr")
