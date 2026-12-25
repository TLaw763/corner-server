"""qBittorrent's settings, through its API (T-025). Safe to run again: it
changes only what differs from corner's settings, and leaves alone the
categories and settings corner doesn't manage."""
import json
import os

import downloadkit as dk
from corner import setupkit as kit

qbit = dk.Qbit(kit.local_url(kit.setting("qbit_port")), kit.setting("qbit_password"))


def signed_in():
    try:
        return qbit.login() or "refused"
    except OSError:
        return None   # not answering yet


if kit.wait_until(signed_in, "qBittorrent") == "refused":
    container = f"{os.environ.get('CORNER_PROJECT', 'corner')}-qbittorrent-1"
    kit.fail("qBittorrent refused corner's password (changed in its page?). corner puts its own back "
             f"while qBittorrent is stopped: docker stop {container}, then corner up")

try:
    ratio = float(kit.setting("seed_ratio") or "2.0")
except ValueError:
    kit.fail("seed_ratio must be a number like 2.0")
wanted = dk.seeding_prefs(ratio, int(kit.setting("seed_days")), int(kit.setting("seed_idle_hours")),
                          int(kit.setting("max_downloads")), int(kit.setting("max_uploads")),
                          int(kit.setting("max_active")), int(kit.setting("peer_port")))
current = qbit.json("/app/preferences")
diff = dk.changed(current, dk.wanted_prefs(current, wanted))
if diff:
    qbit.post("/app/setPreferences", {"json": json.dumps(diff)})
    kit.say("qBittorrent settings set: " + ", ".join(sorted(diff)))

# One category per library: Sonarr files under tv (and anime), Radarr under movies.
categories = qbit.json("/torrents/categories") or {}
for name in dk.categories():
    path = f"{dk.DOWNLOADS}/{name}"
    have = categories.get(name)
    if have is None:
        qbit.post("/torrents/createCategory", {"category": name, "savePath": path})
        kit.say(f"category {name} → {path}")
    elif (have.get("savePath") or "").rstrip("/") != path:
        qbit.post("/torrents/editCategory", {"category": name, "savePath": path})
        kit.say(f"category {name} moved to {path}")

kit.done(f"qBittorrent ready: seeding stops at ratio {ratio:g}, {kit.setting('seed_days')} days "
         f"or {kit.setting('seed_idle_hours')} h idle")
