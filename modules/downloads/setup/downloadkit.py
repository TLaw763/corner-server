"""What the downloads steps share (T-025). Pure where it can be, so
cli/tests/test_downloads.py checks it without the apps; the steps run against
the real apps in CI (scripts/ci-core-up.sh)."""
import base64
import hashlib
import hmac
import http.cookiejar
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from corner import setupkit as kit

# qBittorrent keeps its web password as PBKDF2-HMAC-SHA512, 100,000 rounds,
# a 16-byte salt and a 64-byte key, written "@ByteArray(<salt>:<key>)" in base64.
PBKDF2_ROUNDS = 100_000
USERNAME = "admin"
CONF = "qBittorrent/qBittorrent.conf"   # under qBittorrent's /config

# Inside the install's network the apps reach each other by service name and
# their own ports, whatever the owner publishes them on; qBittorrent listens on
# its published port (see compose.yml), so Sonarr and Radarr use that one.
QBIT_HOST = "qbittorrent"
PROWLARR_URL = "http://prowlarr:9696"
FLARESOLVERR_URL = "http://flaresolverr:8191/"
APPS = {   # module -> (app, its address for Prowlarr, qBittorrent category)
    "series": ("Sonarr", "http://sonarr:8989", "tv"),
    "movies": ("Radarr", "http://radarr:7878", "movies"),
}
DOWNLOADS = "/data/media/downloads"
# Anime (T-026) is Sonarr's too, told apart by tag: its own category, so its
# own downloads folder. The names are the anime module's (modules/anime).
ANIME = "anime"   # module, Sonarr tag and qBittorrent category
ANIME_FOLDER = "/data/media/anime"
ANIME_PROFILES = {"dub": "Anime - English Dub", "japanese": "Anime - Japanese", "dual": "Anime - Dual Audio"}
FLARE_TAG = "flaresolverr"


def modules_on():
    """The modules this install runs (corner.env's COMPOSE_PROFILES)."""
    return {m for m in os.environ.get("COMPOSE_PROFILES", "").split(",") if m}


def media_on():
    """Which of series/movies are on, in a fixed order."""
    on = modules_on()
    return [m for m in APPS if m in on]


def categories():
    """qBittorrent's categories: one per library folder."""
    return [category for _, _, category in APPS.values()] + ([ANIME] if ANIME in modules_on() else [])


def find_client(clients, host, name, category, category_field):
    """corner's qBittorrent client for one category among an app's download
    clients: on our qBittorrent with that category, else by its name. Sonarr
    has two when anime is on, so neither may be taken for the other."""
    qbit = [c for c in clients if c["implementation"] == "QBittorrent"]
    ours = [c for c in qbit if field_values(c).get("host") == host]
    return (next((c for c in ours if field_values(c).get(category_field) == category), None)
            or next((c for c in qbit if c["name"] == name), None)
            or next((c for c in ours if category != ANIME and not c.get("tags")
                     and field_values(c).get(category_field) != ANIME), None))


def pbkdf2_value(password, salt=None):
    salt = os.urandom(16) if salt is None else salt
    key = hashlib.pbkdf2_hmac("sha512", password.encode(), salt, PBKDF2_ROUNDS, 64)
    return f"@ByteArray({base64.b64encode(salt).decode()}:{base64.b64encode(key).decode()})"


def pbkdf2_matches(value, password):
    m = re.fullmatch(r'"?@ByteArray\(([A-Za-z0-9+/=]+):([A-Za-z0-9+/=]+)\)"?', (value or "").strip())
    if not m:
        return False
    salt, key = base64.b64decode(m.group(1)), base64.b64decode(m.group(2))
    got = hashlib.pbkdf2_hmac("sha512", password.encode(), salt, PBKDF2_ROUNDS, len(key))
    return hmac.compare_digest(got, key)


# Where the login lives in qBittorrent.conf: [WebUI] since qBittorrent 5.x
# moved it there on its first start (MigrationVersion 12), [Preferences] with a
# "WebUI\" prefix before. corner reads both, and writes the one the file uses.
_LOGIN_KEYS = {"Preferences": ("WebUI\\Username", "WebUI\\Password_PBKDF2"),
               "WebUI": ("Username", "Password_PBKDF2")}


def _sections(text):
    """(section, line) for every line; section None before the first header."""
    section = None
    for line in text.splitlines():
        head = re.fullmatch(r"\[(.+)\]", line.strip())
        if head:
            section = head.group(1)
        yield section, line, bool(head)


def conf_password(text):
    """The saved password hash in a qBittorrent.conf, or None."""
    for section, line, _ in _sections(text):
        keys = _LOGIN_KEYS.get(section)
        if keys and line.split("=", 1)[0] == keys[1]:
            return line.split("=", 1)[1]
    return None


def with_password(text, password, salt=None):
    """qBittorrent.conf text with corner's user and password, everything else
    as it was. Old login lines in either place are dropped, so there's one."""
    home = "WebUI" if any(head and section == "WebUI" for section, _, head in _sections(text)) else "Preferences"
    user_key, pw_key = _LOGIN_KEYS[home]
    ours = [f"{user_key}={USERNAME}", f'{pw_key}="{pbkdf2_value(password, salt)}"']
    out, placed = [], False
    for section, line, head in _sections(text):
        keys = _LOGIN_KEYS.get(section)
        if not head and keys and line.split("=", 1)[0] in keys:
            continue
        out.append(line)
        if head and section == home and not placed:
            out.extend(ours)
            placed = True
    if not placed:
        if out and out[-1].strip():
            out.append("")
        out.append(f"[{home}]")
        out.extend(ours)
    return "\n".join(out) + "\n"


def seeding_prefs(ratio, days, idle_hours, downloads, uploads, active, peer_port):
    """qBittorrent preferences corner keeps (Clarence's): where downloads go,
    when seeding stops (then Sonarr/Radarr remove the torrent), the queue."""
    return {
        "save_path": DOWNLOADS,
        "temp_path_enabled": False,
        "auto_tmm_enabled": True,               # a torrent's category decides its folder
        "torrent_changed_tmm_enabled": True,
        "save_path_changed_tmm_enabled": True,
        "category_changed_tmm_enabled": True,
        "max_ratio_enabled": True,
        "max_ratio": ratio,
        "max_seeding_time_enabled": True,
        "max_seeding_time": days * 24 * 60,      # minutes
        "max_inactive_seeding_time_enabled": True,
        "max_inactive_seeding_time": idle_hours * 60,
        "max_ratio_act": 0,                      # stop (not remove): the *arr removes it after import
        "queueing_enabled": True,
        "max_active_downloads": downloads,
        "max_active_uploads": uploads,
        "max_active_torrents": active,
        "upnp": False,                           # no router changes behind the owner's back
        "listen_port": peer_port,
        "random_port": False,
        # No sign-in from the home network, until an admin turns it on in the
        # hub (wanted_prefs). Not 172.16.0.0/12: Docker's own
        # networks live there, and traffic Docker relays (IPv6, hairpin NAT)
        # arrives from its gateway, so an outside visitor could skip the login.
        "bypass_auth_subnet_whitelist_enabled": True,
        "bypass_auth_subnet_whitelist": "10.0.0.0/8\n192.168.0.0/16",
    }


def wanted_prefs(current, wanted):
    """The sign-in switch only on the first run, when there's no network list
    yet: from then on it's the admin's, in the hub (T-046). A list that differs
    (edited, or corner's changed) is put right without touching the switch."""
    networks = "bypass_auth_subnet_whitelist"
    if not (current.get(networks) or "").strip():
        return wanted
    return {k: v for k, v in wanted.items() if k != networks + "_enabled"}


def changed(current, wanted):
    """The wanted preferences qBittorrent doesn't have yet."""
    def same(a, b):
        if isinstance(b, float) or isinstance(a, float):
            try:
                return abs(float(a) - float(b)) < 1e-6
            except (TypeError, ValueError):
                return False
        if isinstance(b, str) and isinstance(a, str):
            return a.replace(",", "\n").split() == b.split()
        return a == b
    return {k: v for k, v in wanted.items() if not same(current.get(k), v)}


def pick_indexers(schema, existing, wanted, cloudflare, flare_tag=None):
    """Which of the site's indexers to add.

    schema: Prowlarr's definitions; existing: indexers it has; wanted and
    cloudflare: the site's lists (a name in cloudflare is wanted too);
    flare_tag: the id of Prowlarr's flaresolverr tag. A name
    matches a definition's name or definitionName, case ignored. Returns
    (to_add, retag, problems): definitions to add as (definition, through
    FlareSolverr), existing indexers that should be tagged for FlareSolverr,
    and lines for names corner can't add."""
    by_name = {}
    for d in schema:
        for n in (d.get("name"), d.get("definitionName")):
            if n:
                by_name.setdefault(n.lower(), d)
    have = {(i.get("definitionName") or "").lower(): i for i in existing}
    picked, problems = {}, []   # definitionName -> [definition, through FlareSolverr]
    for name, through in [(n, False) for n in wanted] + [(n, True) for n in cloudflare]:
        name = name.strip() if isinstance(name, str) else ""
        if not name:
            continue
        d = by_name.get(name.lower())
        if d is None:
            problems.append(f"Prowlarr has no indexer called '{name}': check the name in Prowlarr (Indexers > Add)")
        elif d.get("privacy") != "public":
            problems.append(f"'{name}' needs an account: add it in Prowlarr's own page (Indexers > Add), "
                            "and take it out of the indexers setting")
        else:   # one site under two names counts once
            entry = picked.setdefault(d["definitionName"].lower(), [d, False])
            entry[1] = entry[1] or through
    to_add, retag = [], []
    for key, (d, through) in picked.items():
        found = have.get(key)
        if found is None:
            to_add.append((d, through))
        elif through and flare_tag not in (found.get("tags") or []):
            retag.append(found)
    problems = list(dict.fromkeys(problems))
    return to_add, retag, problems


def field_values(item):
    return {f["name"]: f.get("value") for f in item.get("fields", [])}


def set_fields(item, values):
    for f in item["fields"]:
        if f["name"] in values:
            f["value"] = values[f["name"]]
    return item


class Qbit:
    """qBittorrent's web API: form posts, a session cookie."""

    def __init__(self, base, password, timeout=30):
        self.base = base.rstrip("/") + "/api/v2"
        self.timeout = timeout
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.password = password

    def call(self, path, form=None):
        data = None if form is None else urllib.parse.urlencode(form).encode()
        req = urllib.request.Request(self.base + path, data=data, method="POST" if data is not None else "GET")
        try:
            with self.opener.open(req, timeout=self.timeout) as res:
                return res.status, res.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as err:
            with err:
                return err.code, err.read(4000).decode("utf-8", "replace")

    def login(self):
        status, text = self.call("/auth/login", {"username": USERNAME, "password": self.password})
        # qBittorrent 5: 204 when signed in, 401 for a wrong password
        # (older ones: 200 "Ok." or 200 "Fails.").
        if status in (200, 204) and text.strip() in ("Ok.", ""):
            return True
        if status == 403:
            kit.fail("qBittorrent has locked corner out after failed sign-ins: wait an hour, then run corner up")
        return False

    def json(self, path, form=None):
        status, text = self.call(path, form)
        if status != 200:
            raise kit.HttpError(status, text)
        return json.loads(text) if text.strip() else None

    def post(self, path, form):
        status, text = self.call(path, form)
        if status != 200:
            raise kit.HttpError(status, text.strip() or path)

    def restart(self, sleep=time.sleep, down_within=30):
        """Stop qBittorrent cleanly (it saves its torrents first); its container
        starts it again. Its sign-in bans are gone then: it only keeps them in memory."""
        status, text = self.call("/app/shutdown", {})
        if status not in (200, 204):
            raise kit.HttpError(status, text.strip() or "qBittorrent didn't restart")
        for _ in range(down_within * 2):   # until it's gone, or a new one no longer knows our session
            try:
                if self.call("/app/version")[0] != 200:
                    break
            except OSError:
                break
            sleep(0.5)

        def back():
            try:
                return self.login()
            except OSError:
                return False
        kit.wait_until(back, "qBittorrent", sleep=sleep)


def sign_in_refused(err):
    """Whether Sonarr or Radarr says qBittorrent refused the login it was given:
    their check blames the user name field, whatever language they speak."""
    return err.status == 400 and re.search(r'"propertyName"\s*:\s*"(username|password)"', str(err), re.I) is not None


def save_client(save, qbit):
    """Save corner's login in Sonarr or Radarr, which try it first. After a
    restore onto a new disk they start with the old password, and qBittorrent
    bans an address for an hour after five wrong ones, so then it refuses the
    right one too: restart it once and save again."""
    try:
        return save()
    except kit.HttpError as err:
        if not sign_in_refused(err):
            raise
    kit.say("qBittorrent refused the sign-in (locked out after old passwords?): restarting it once")
    qbit.restart()
    return save()


# Seerr (T-025 B). Its permission bits, from Seerr's lib/permissions.
SEERR_ADMIN = 2
SEERR_REQUEST = 32
SEERR_AUTO_APPROVE = 128 | 256 | 512   # all, movies, TV
SEERR_URL_FOR = {"series": "sonarr", "movies": "radarr"}
QUALITY_PROFILES = {"1080p": "HD-1080p", "720p": "HD-720p"}
LIBRARY_TYPES = ("show", "movie")


def seerr_server(module, api_key, profile, existing=None, anime=None):
    """Seerr's settings for Sonarr or Radarr (Clarence's): the default server,
    corner's quality profile and root folder, search on add. Seerr keeps
    whatever it's sent, so every field its requests read is set. Fields corner
    doesn't manage (tags, the owner's renames) are kept from `existing`.
    anime: (its profile, its Sonarr tag id) when the anime module is on (T-026);
    without it, anime goes where other shows go."""
    app = SEERR_URL_FOR[module]
    item = dict(existing or {})
    item.update({
        "name": item.get("name") or app.capitalize(),
        "hostname": app,
        "port": 8989 if module == "series" else 7878,
        "apiKey": api_key,
        "useSsl": False,
        "baseUrl": "",
        "activeProfileId": profile["id"],
        "activeProfileName": profile["name"],
        "activeDirectory": "/data/media/tv" if module == "series" else "/data/media/movies",
        "is4k": False,
        "isDefault": True,
        "syncEnabled": item.get("syncEnabled", False),
        "preventSearch": False,          # search as soon as a request is approved
        "tagRequests": item.get("tagRequests", False),
        "tags": item.get("tags", []),
        "externalUrl": item.get("externalUrl", ""),
    })
    if module == "series":
        item.update({
            "seriesType": "standard",
            "animeSeriesType": "anime",
            "activeAnimeProfileId": (anime[0] if anime else profile)["id"],
            "activeAnimeProfileName": (anime[0] if anime else profile)["name"],
            "activeAnimeDirectory": ANIME_FOLDER if anime else "/data/media/tv",
            "animeTags": sorted({*(item.get("animeTags") or []), *([anime[1]] if anime else [])}),
            "enableSeasonFolders": True,
            "monitorNewItems": "all",    # new seasons of a requested show are grabbed too
        })
    else:
        item["minimumAvailability"] = "released"
    return item


def server_differs(have, want):
    """Whether Seerr's saved server lacks something corner sets."""
    keys = [k for k in want if k not in ("name", "tags", "animeTags", "externalUrl", "syncEnabled", "tagRequests", "id")]
    return any(have.get(k) != want[k] for k in keys) \
        or not set(want.get("animeTags") or []) <= set(have.get("animeTags") or [])


def libraries_to_enable(libraries):
    """Seerr's copy of Jellyfin's libraries: the show and movie ones it doesn't use yet."""
    return [lib for lib in libraries if lib.get("type") in LIBRARY_TYPES and not lib.get("enabled")]


def users_to_import(jellyfin_users, seerr_users):
    """Jellyfin user ids Seerr doesn't have yet (Seerr writes them without dashes)."""
    have = {(u.get("jellyfinUserId") or "").replace("-", "").lower() for u in seerr_users}
    return [u["id"] for u in jellyfin_users if u["id"].replace("-", "").lower() not in have]
