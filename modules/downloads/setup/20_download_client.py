"""Sonarr and Radarr download through qBittorrent (T-025). Safe to run
again: it looks before it changes anything, and leaves alone other download
clients the owner added."""
import downloadkit as dk
from corner import setupkit as kit

NAME = "qBittorrent"
host, port = dk.QBIT_HOST, int(kit.setting("qbit_port"))
password = kit.setting("qbit_password")
done = []

for module in dk.media_on():
    app, _, category = dk.APPS[module]
    key = kit.setting("api_key", module)
    if not key:
        kit.fail(f"no {app} API key: run corner up again (it makes one)")
    base = kit.local_url(kit.setting("port", module)) + "/api/v3"
    headers = {"X-Api-Key": key}

    def api(method, path, body=None):
        return kit.request(method, base + path, body, headers)

    kit.wait_until(lambda: api("GET", "/system/status"), app)
    cat_field = "tvCategory" if module == "series" else "movieCategory"
    ours = {"host": host, "port": port, "useSsl": False, "username": dk.USERNAME, cat_field: category}

    existing = next((c for c in api("GET", "/downloadclient")
                     if c["implementation"] == "QBittorrent"
                     and (c["name"] == NAME or dk.field_values(c).get("host") == host)), None)
    if existing is None:
        client = next(s for s in api("GET", "/downloadclient/schema") if s["implementation"] == "QBittorrent")
        client.update(name=NAME, enable=True, removeCompletedDownloads=True, removeFailedDownloads=True)
        dk.set_fields(client, {**ours, "password": password})
        api("POST", "/downloadclient", client)   # the app tests it before saving
        kit.say(f"{app} downloads through qBittorrent (category {category})")
    else:
        # The saved password comes back as ********: test the saved client
        # instead, and rewrite it if it points elsewhere or fails.
        fields = dk.field_values(existing)
        works = all(fields.get(k) == v for k, v in ours.items()) and existing.get("removeCompletedDownloads")
        if works:
            try:
                api("POST", "/downloadclient/test", existing)
            except kit.HttpError:
                works = False
        if not works:
            existing.update(enable=True, removeCompletedDownloads=True, removeFailedDownloads=True)
            dk.set_fields(existing, {**ours, "password": password})
            api("PUT", f"/downloadclient/{existing['id']}", existing)
            kit.say(f"{app}'s qBittorrent client updated to corner's settings")

    # Imports as hard links (one copy on disk while it seeds), and finished
    # downloads handled by the app, which removes them once seeding stops.
    media = api("GET", "/config/mediamanagement")
    if not media.get("copyUsingHardlinks"):
        media["copyUsingHardlinks"] = True
        api("PUT", f"/config/mediamanagement/{media['id']}", media)
        kit.say(f"{app} imports with hard links")
    handling = api("GET", "/config/downloadclient")
    if not handling.get("enableCompletedDownloadHandling"):
        handling["enableCompletedDownloadHandling"] = True
        api("PUT", f"/config/downloadclient/{handling['id']}", handling)
        kit.say(f"{app} handles finished downloads")
    done.append(app)

kit.done(f"{' and '.join(done)} download through qBittorrent" if done else "no Series or Movies to set up")
