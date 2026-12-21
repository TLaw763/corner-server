"""Jellyfin's side of anime (T-026): an Anime library on the anime folder.
Sonarr's Jellyfin connection (the series module's) already covers it. Needs
corner's Jellyfin key (D-024); skipped with a note until it exists."""
from urllib.parse import urlencode

from corner import setupkit as kit

PATH = "/data/media/anime"   # same in both containers
LIBRARY = "Anime"

jf, key = kit.jellyfin()
headers = kit.jellyfin_headers(key)

folders = kit.request("GET", jf + "/Library/VirtualFolders", headers=headers) or []
if not any(p.rstrip("/") == PATH for f in folders for p in f.get("Locations") or []):
    if any(f.get("Name") == LIBRARY for f in folders):
        kit.fail(f"Jellyfin already has a library called '{LIBRARY}' on other folders: "
                 f"add {PATH} to it in Jellyfin (Dashboard > Libraries), then run corner up")
    query = urlencode({"name": LIBRARY, "collectionType": "tvshows", "refreshLibrary": "true"})
    # Both default to off through the API: no posters or episode names, and
    # new files unseen until a scan (T-037).
    options = {"PathInfos": [{"Path": PATH}], "EnableInternetProviders": True, "EnableRealtimeMonitor": True}
    kit.request("POST", f"{jf}/Library/VirtualFolders?{query}", {"LibraryOptions": options}, headers)
    kit.say(f"Jellyfin library '{LIBRARY}' added on {PATH}")

kit.done(f"Jellyfin: '{LIBRARY}' library")
