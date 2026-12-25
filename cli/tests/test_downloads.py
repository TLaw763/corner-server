"""The downloads module as shipped (T-025): it scans clean, renders with
series and/or movies, and its pure helpers (qBittorrent's password, the
indexer list of D-027) do what the steps rely on. The steps themselves run
against real apps in CI (scripts/ci-core-up.sh, ci-check-downloads.py)."""
import contextlib
import importlib
import io
import subprocess
import sys
import unittest

from corner import REPO_ROOT
from corner.errors import CornerError
from corner.setupkit import HttpError
from corner.modules import scan
from corner.render import plan, render
from corner.site import load_site, read_env

from .helpers import TempTree

MODULES = REPO_ROOT / "modules"
PATHS = [REPO_ROOT / "core", MODULES]
SETUP = MODULES / "downloads" / "setup"


def kit():
    sys.path.insert(0, str(SETUP))
    try:
        return importlib.import_module("downloadkit")
    finally:
        sys.path.remove(str(SETUP))


dk = kit()


class DownloadsModuleTests(TempTree):
    def site_with(self, *mods, extra=""):
        body = "".join(f"[modules.{m}]\n" for m in mods)
        return load_site(self.write("data/site.toml", f'''
            [site]
            name = "T"
            data_dir = "{self.root / 'data'}"
            [core]
            media_dir = "{self.root / 'media'}"
            {body}{extra}
        '''))

    def test_scans_clean(self):
        mods, broken = scan([MODULES])
        self.assertNotIn("downloads", broken)
        steps = mods["downloads"].setup
        self.assertEqual([s["id"] for s in steps], ["qbit-password", "sign-in", "qbittorrent", "download-client", "prowlarr", "seerr"])
        self.assertEqual([s["id"] for s in steps if s.get("before_start")], ["qbit-password", "sign-in"])
        self.assertEqual([s.get("uses") for s in steps if s.get("uses")], [["series", "movies"]] * 3)
        for path in [*(s["run"] for s in steps), "setup/downloadkit.py"]:
            subprocess.run([sys.executable, "-m", "py_compile", str(MODULES / "downloads" / path)], check=True,
                           env={"PYTHONDONTWRITEBYTECODE": "1"})

    def test_needs_series_or_movies(self):
        with self.assertRaises(CornerError) as cm:
            plan(self.site_with("downloads"), PATHS)
        self.assertIn("media-manager", "\n".join(cm.exception.problems))
        for other in ("series", "movies"):
            ordered, _ = plan(self.site_with("downloads", other), PATHS)
            self.assertEqual([m.id for m in ordered][-1], "downloads")   # after the app it sets up

    def test_renders_with_defaults_and_makes_the_secrets(self):
        site = self.site_with("series", "movies", "downloads")
        ordered, values = plan(site, PATHS)
        v = values["downloads"]
        self.assertEqual((v["qbit_port"], v["peer_port"], v["prowlarr_port"]), (8080, 6881, 9696))
        self.assertEqual((v["seed_ratio"], v["seed_days"], v["seed_idle_hours"]), ("2.0", 7, 24))
        self.assertEqual((v["max_downloads"], v["max_uploads"], v["max_active"]), (3, 7, 10))
        self.assertEqual(v["indexers"], [])
        render(site, PATHS)
        env = read_env(self.root / "data" / "corner.env")
        self.assertIn("downloads", env["COMPOSE_PROFILES"].split(","))
        self.assertEqual(env["CORNER_DOWNLOADS__INDEXERS"], "[]")
        secrets = read_env(self.root / "data" / ".env")
        for key in ("CORNER_DOWNLOADS__QBIT_PASSWORD", "CORNER_DOWNLOADS__PROWLARR_API_KEY"):
            self.assertRegex(secrets[key], r"^[0-9a-f]{32}$")
            self.assertNotIn(secrets[key], (self.root / "data" / "corner.env").read_text())

    def test_the_indexer_list_reaches_the_steps_as_json(self):
        site = self.site_with("movies", "downloads", extra='indexers = ["Some Site"]\ncloudflare_indexers = ["Other"]\n')
        render(site, PATHS)
        env = read_env(self.root / "data" / "corner.env")
        self.assertEqual(env["CORNER_DOWNLOADS__INDEXERS"], '["Some Site"]')
        self.assertEqual(env["CORNER_DOWNLOADS__CLOUDFLARE_INDEXERS"], '["Other"]')

    def test_seed_ratio_is_checked(self):
        with self.assertRaisesRegex(Exception, "seed_ratio"):
            plan(self.site_with("series", "downloads", extra='seed_ratio = "lots"\n'), PATHS)


class PasswordTests(unittest.TestCase):
    # qBittorrent's own hash of its old default password "adminadmin", as it
    # writes it: an independent check that corner's hashing matches.
    KNOWN = ("@ByteArray(ARQ77eY1NUZaQsuDHbIMCA==:0WMRkYTUWVT9wVvdDtHAjU9b3b7uB8NR1Gur2hmQCvCDpm39Q+"
             "PsJRJPaCU51dEiz+dTzh8qbPsL8WkFljQYFQ==)")

    def test_matches_qbittorrents_own_hash(self):
        self.assertTrue(dk.pbkdf2_matches(self.KNOWN, "adminadmin"))
        self.assertTrue(dk.pbkdf2_matches(f'"{self.KNOWN}"', "adminadmin"))
        self.assertFalse(dk.pbkdf2_matches(self.KNOWN, "adminadmin2"))
        self.assertFalse(dk.pbkdf2_matches(None, "x"))
        self.assertFalse(dk.pbkdf2_matches("plain", "plain"))

    def test_our_hash_round_trips_and_is_salted(self):
        a, b = dk.pbkdf2_value("pw"), dk.pbkdf2_value("pw")
        self.assertNotEqual(a, b)
        self.assertTrue(dk.pbkdf2_matches(a, "pw") and dk.pbkdf2_matches(b, "pw"))
        self.assertEqual(dk.pbkdf2_value("adminadmin", salt=bytes.fromhex("01143bede63535465a42cb831db20c08")), self.KNOWN)

    def test_new_config(self):
        text = dk.with_password("", "pw")
        self.assertTrue(text.startswith("[Preferences]\nWebUI\\Username=admin\nWebUI\\Password_PBKDF2=\"@ByteArray("))
        self.assertTrue(dk.pbkdf2_matches(dk.conf_password(text), "pw"))

    def test_old_layout_keeps_everything_else(self):
        old = '[BitTorrent]\nSession\\Port=1\n\n[Preferences]\nWebUI\\Password_PBKDF2="x"\nGeneral\\Locale=en\nWebUI\\Username=bob\n'
        text = dk.with_password(old, "pw")
        self.assertIn("Session\\Port=1", text)
        self.assertIn("General\\Locale=en", text)
        self.assertNotIn("bob", text)
        self.assertEqual(text.count("Password_PBKDF2"), 1)
        self.assertTrue(dk.pbkdf2_matches(dk.conf_password(text), "pw"))

    def test_qbittorrent_5_layout(self):
        # What qBittorrent 5.3 leaves after its first start: the login under [WebUI].
        migrated = ('[Meta]\nMigrationVersion=12\n\n[Preferences]\nConnection\\ResolvePeerCountries=true\n\n'
                    f'[WebUI]\nPassword_PBKDF2="{self.KNOWN}"\nUsername=admin\nPort=8080\n')
        self.assertTrue(dk.pbkdf2_matches(dk.conf_password(migrated), "adminadmin"))
        text = dk.with_password(migrated, "pw")
        self.assertEqual(text.count("Password_PBKDF2"), 1)
        self.assertIn("[WebUI]\nUsername=admin\nPassword_PBKDF2=", text)
        self.assertIn("Port=8080", text)
        self.assertNotIn("WebUI\\Password_PBKDF2", text)
        self.assertTrue(dk.pbkdf2_matches(dk.conf_password(text), "pw"))


class LockedOutTests(unittest.TestCase):
    """Sonarr with an old password gets itself banned from qBittorrent, which
    then refuses the right password too (seen in CI's restore onto a new disk)."""
    REFUSED = HttpError(400, '[{"propertyName": "Username", "errorMessage": "Authentication Failure"}]')

    class FakeQbit(dk.Qbit):
        """Answers in order; an answer that's an exception is raised."""
        def __init__(self, *answers):
            super().__init__("http://x", "pw")
            self.answers, self.asked = list(answers), []

        def call(self, path, form=None):
            self.asked.append(path)
            answer = self.answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

    def save(self, *results):
        results, restarts = list(results), []

        def once():
            result = results.pop(0)
            if isinstance(result, Exception):
                raise result
            return result
        qbit = type("Q", (), {"restart": lambda self: restarts.append(1)})()
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                return dk.save_client(once, qbit), len(restarts)
        except HttpError as err:
            return err, len(restarts)

    def test_restarts_only_when_the_sign_in_was_refused_and_only_once(self):
        self.assertEqual(self.save("saved"), ("saved", 0))
        self.assertEqual(self.save(self.REFUSED, "saved"), ("saved", 1))
        self.assertEqual(self.save(self.REFUSED, self.REFUSED), (self.REFUSED, 1))
        for other in (HttpError(400, '[{"propertyName": "TvCategory", "errorMessage": "no"}]'), HttpError(401, "Username")):
            self.assertEqual(self.save(other), (other, 0))

    def test_restart_waits_for_it_to_go_and_come_back(self):
        gone = ConnectionRefusedError()
        for went in (gone, (403, "Forbidden")):   # seen while it's away, or only once it's back
            qbit = self.FakeQbit((200, ""), (200, "v5"), went, gone, (204, ""))
            qbit.restart(sleep=lambda s: None)
            self.assertEqual(qbit.asked, ["/app/shutdown", "/app/version", "/app/version", "/auth/login", "/auth/login"])

    def test_restart_refused_is_an_error(self):
        with self.assertRaises(HttpError):
            self.FakeQbit((403, "Forbidden")).restart(sleep=lambda s: None)


class IndexerListTests(unittest.TestCase):
    SCHEMA = [
        {"name": "Open Site", "definitionName": "opensite", "privacy": "public"},
        {"name": "Cloudy", "definitionName": "cloudy", "privacy": "public"},
        {"name": "Members", "definitionName": "members", "privacy": "private"},
        {"name": "Half Open", "definitionName": "halfopen", "privacy": "semiPrivate"},
    ]

    def pick(self, wanted, cloudflare=(), existing=()):
        return dk.pick_indexers(self.SCHEMA, list(existing), list(wanted), list(cloudflare), flare_tag=7)

    def test_names_match_either_name_any_case(self):
        to_add, retag, problems = self.pick(["open site", "CLOUDY"])
        self.assertEqual(([d["definitionName"] for d, _ in to_add], retag, problems), (["opensite", "cloudy"], [], []))

    def test_cloudflare_names_are_added_too_and_go_through_flaresolverr(self):
        to_add, _, _ = self.pick(["Open Site"], ["cloudy"])
        self.assertEqual([(d["definitionName"], through) for d, through in to_add],
                         [("opensite", False), ("cloudy", True)])

    def test_one_site_under_two_names_counts_once(self):
        to_add, _, _ = self.pick(["Open Site", "opensite"], ["OPENSITE"])
        self.assertEqual([(d["definitionName"], through) for d, through in to_add], [("opensite", True)])

    def test_already_there_is_left_alone_or_only_retagged(self):
        existing = [{"definitionName": "opensite", "tags": []}, {"definitionName": "cloudy", "tags": [7]}]
        to_add, retag, problems = self.pick(["Open Site"], ["Cloudy"], existing)
        self.assertEqual((to_add, retag, problems), ([], [], []))
        to_add, retag, _ = self.pick([], ["Open Site"], existing)
        self.assertEqual((to_add, retag), ([], [existing[0]]))

    def test_unknown_and_login_sites_are_problems(self):
        to_add, _, problems = self.pick(["Nope", "Members", "Half Open", "Open Site", "Nope"])
        self.assertEqual([d["definitionName"] for d, _ in to_add], ["opensite"])
        self.assertEqual(len(problems), 3)   # "Nope" once
        self.assertIn("no indexer called 'Nope'", problems[0])
        self.assertIn("'Members' needs an account", problems[1])
        self.assertIn("'Half Open' needs an account", problems[2])

    def test_blank_entries_are_ignored(self):
        self.assertEqual(self.pick(["", "  ", None]), ([], [], []))


class PrefsTests(unittest.TestCase):
    def test_clarences_limits_in_qbittorrents_units(self):
        p = dk.seeding_prefs(2.0, 7, 24, 3, 7, 10, 6881)
        self.assertEqual((p["max_ratio"], p["max_seeding_time"], p["max_inactive_seeding_time"]), (2.0, 10080, 1440))
        self.assertEqual(p["max_ratio_act"], 0)   # stop, so Sonarr/Radarr remove it after import
        self.assertFalse(p["upnp"])

    def test_changed_ignores_what_qbittorrent_already_has(self):
        wanted = {"max_ratio": 2.0, "upnp": False, "bypass_auth_subnet_whitelist": "10.0.0.0/8\n192.168.0.0/16"}
        have = {"max_ratio": 2, "upnp": False, "bypass_auth_subnet_whitelist": "10.0.0.0/8, 192.168.0.0/16"}
        self.assertEqual(dk.changed(have, wanted), {})
        self.assertEqual(dk.changed({**have, "max_ratio": -1}, wanted), {"max_ratio": 2.0})


class SignInSwitchTests(unittest.TestCase):
    """qBittorrent's sign-in at home: off to begin with, then the admin's (T-046)."""
    def test_set_once_then_left_alone(self):
        wanted = dk.seeding_prefs(2.0, 7, 24, 3, 7, 10, 6881)
        switch = "bypass_auth_subnet_whitelist_enabled"
        self.assertIs(dk.wanted_prefs({switch: False, "bypass_auth_subnet_whitelist": ""}, wanted)[switch], True)
        turned_on = {**wanted, switch: False}
        self.assertEqual(dk.changed(turned_on, dk.wanted_prefs(turned_on, wanted)), {})

    def test_another_network_list_doesnt_turn_it_off(self):
        wanted = dk.seeding_prefs(2.0, 7, 24, 3, 7, 10, 6881)
        networks = "bypass_auth_subnet_whitelist"
        edited = {**wanted, networks + "_enabled": False, networks: "10.0.0.0/8\n192.168.0.0/16\n100.64.0.0/10"}
        self.assertEqual(dk.changed(edited, dk.wanted_prefs(edited, wanted)), {networks: wanted[networks]})


class MediaOnTests(unittest.TestCase):
    def test_reads_compose_profiles(self):
        import os
        old = os.environ.get("COMPOSE_PROFILES")
        try:
            os.environ["COMPOSE_PROFILES"] = "core,movies,downloads"
            self.assertEqual(dk.media_on(), ["movies"])
            os.environ["COMPOSE_PROFILES"] = "movies,series"
            self.assertEqual(dk.media_on(), ["series", "movies"])
        finally:
            if old is None:
                os.environ.pop("COMPOSE_PROFILES", None)
            else:
                os.environ["COMPOSE_PROFILES"] = old


class SeerrHelperTests(unittest.TestCase):
    PROFILE = {"id": 4, "name": "HD-1080p"}

    def test_sonarr_server_is_clarences(self):
        item = dk.seerr_server("series", "k", self.PROFILE)
        self.assertEqual((item["hostname"], item["port"], item["activeDirectory"], item["isDefault"], item["is4k"]),
                         ("sonarr", 8989, "/data/media/tv", True, False))
        self.assertEqual((item["enableSeasonFolders"], item["monitorNewItems"], item["preventSearch"]), (True, "all", False))
        self.assertEqual((item["activeProfileId"], item["activeProfileName"], item["seriesType"]), (4, "HD-1080p", "standard"))
        self.assertNotIn("minimumAvailability", item)

    def test_anime_gets_its_own_folder_profile_and_tag(self):
        anime = ({"id": 7, "name": "Anime - English Dub"}, 1)
        item = dk.seerr_server("series", "k", self.PROFILE, {"animeTags": [5]}, anime)
        self.assertEqual((item["activeAnimeDirectory"], item["activeAnimeProfileId"], item["animeTags"]),
                         ("/data/media/anime", 7, [1, 5]))
        self.assertEqual((item["activeDirectory"], item["activeProfileId"]), ("/data/media/tv", 4))
        self.assertTrue(dk.server_differs({**item, "animeTags": [5]}, item))
        self.assertFalse(dk.server_differs({**item, "animeTags": [1, 5, 9]}, item))
        without = dk.seerr_server("series", "k", self.PROFILE)
        self.assertEqual((without["activeAnimeDirectory"], without["animeTags"]), ("/data/media/tv", []))

    def test_sonarrs_two_qbittorrent_clients_are_told_apart(self):
        def client(name, category, tags=(), host="qbittorrent"):
            return {"name": name, "implementation": "QBittorrent", "tags": list(tags),
                    "fields": [{"name": "host", "value": host}, {"name": "tvCategory", "value": category}]}
        tv, anime = client("qBittorrent", "tv"), client("qBittorrent (anime)", "anime", [1])
        def find(clients, name, category):
            return dk.find_client(clients, "qbittorrent", name, category, "tvCategory")
        self.assertIs(find([anime, tv], "qBittorrent", "tv"), tv)
        self.assertIs(find([tv, anime], "qBittorrent (anime)", "anime"), anime)
        self.assertIsNone(find([tv], "qBittorrent (anime)", "anime"))
        self.assertIsNone(find([anime], "qBittorrent", "tv"))
        renamed = client("My client", "shows")   # renamed and moved by hand: still corner's to set back
        self.assertIs(find([anime, renamed], "qBittorrent", "tv"), renamed)
        self.assertIsNone(find([client("Seedbox", "tv", host="elsewhere")], "qBittorrent", "tv"))

    def test_radarr_server_and_what_the_owner_set_is_kept(self):
        existing = {"id": 0, "name": "Movies box", "tags": [3], "externalUrl": "http://x", "activeProfileId": 9}
        item = dk.seerr_server("movies", "k", self.PROFILE, existing)
        self.assertEqual((item["hostname"], item["port"], item["minimumAvailability"]), ("radarr", 7878, "released"))
        self.assertEqual((item["id"], item["name"], item["tags"], item["externalUrl"]), (0, "Movies box", [3], "http://x"))
        self.assertEqual(item["activeProfileId"], 4)   # corner's profile wins
        self.assertFalse(dk.server_differs(item, dk.seerr_server("movies", "k", self.PROFILE)))
        self.assertTrue(dk.server_differs({**item, "apiKey": "old"}, item))

    def test_only_show_and_movie_libraries_not_yet_on(self):
        libs = [{"id": "a", "type": "show", "enabled": False}, {"id": "b", "type": "movie", "enabled": True},
                {"id": "c", "type": "music", "enabled": False}]
        self.assertEqual([lib["id"] for lib in dk.libraries_to_enable(libs)], ["a"])

    def test_users_to_import_ignores_dashes_and_case(self):
        jf = [{"id": "ABCDEF01-2345-6789-abcd-ef0123456789"}, {"id": "00000000000000000000000000000001"}]
        seerr = [{"jellyfinUserId": "abcdef0123456789abcdef0123456789"}, {"jellyfinUserId": None}]
        self.assertEqual(dk.users_to_import(jf, seerr), ["00000000000000000000000000000001"])


class SeerrOwnerTests(unittest.TestCase):
    """corner logins set seerr (D-029), against a fake http."""

    def fake(self, *, owner=False, admin=True, password="pw"):
        calls = []
        state = {"owner": owner}

        def http(method, url, body=None, headers=None, timeout=30):
            calls.append((method, url.split("/", 3)[-1], body))
            if url.endswith("/api/v1/settings/main"):
                if not state["owner"]:
                    raise HttpError(403, "no")
                return {}
            if url.endswith("/Users/AuthenticateByName"):
                if body["Pw"] != password:
                    raise HttpError(401, "bad")
                return {"AccessToken": "t", "User": {"Policy": {"IsAdministrator": admin}}}
            if url.endswith("/Sessions/Logout"):
                return None
            if url.endswith("/api/v1/auth/jellyfin"):
                state["owner"] = True
                return {"id": 1}
            raise AssertionError(url)
        return http, calls

    def test_makes_the_owner_with_an_admin_and_keeps_no_password(self):
        from corner import seerr
        http, calls = self.fake()
        self.assertTrue(seerr.set_owner("http://s", "key", "http://j", "admin", "pw", http=http))
        sent = next(body for _, path, body in calls if path.endswith("auth/jellyfin"))
        self.assertEqual((sent["hostname"], sent["port"], sent["serverType"]), ("jellyfin", 8096, 2))
        self.assertIn(("POST", "Sessions/Logout", None), calls)   # the Jellyfin check signs out again

    def test_already_there_means_nothing_to_do(self):
        from corner import seerr
        http, calls = self.fake(owner=True)
        self.assertFalse(seerr.set_owner("http://s", "key", "http://j", "admin", "pw", http=http))
        self.assertEqual(len(calls), 1)

    def test_refuses_a_wrong_password_or_an_account_that_isnt_admin(self):
        from corner import seerr
        http, calls = self.fake()
        with self.assertRaisesRegex(CornerError, "wrong"):
            seerr.set_owner("http://s", "key", "http://j", "admin", "nope", http=http)
        http, calls = self.fake(admin=False)
        with self.assertRaisesRegex(CornerError, "isn't a Jellyfin admin"):
            seerr.set_owner("http://s", "key", "http://j", "kid", "pw", http=http)
        self.assertFalse([c for c in calls if c[1].endswith("auth/jellyfin")])   # Seerr never asked
