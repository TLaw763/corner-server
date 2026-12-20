"""The downloads module as shipped (T-025): it scans clean, renders with
series and/or movies, and its pure helpers (qBittorrent's password, the
indexer list of D-027) do what the steps rely on. The steps themselves run
against real apps in CI (scripts/ci-core-up.sh, ci-check-downloads.py)."""
import importlib
import subprocess
import sys
import unittest

from corner import REPO_ROOT
from corner.errors import CornerError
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
        self.assertEqual([s["id"] for s in steps], ["qbit-password", "qbittorrent", "download-client", "prowlarr"])
        self.assertEqual([s["id"] for s in steps if s.get("before_start")], ["qbit-password"])
        self.assertEqual([s.get("uses") for s in steps if s.get("uses")], [["series", "movies"]] * 2)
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
