"""The series module as shipped (T-024): it scans clean, renders with the core,
and its steps' helpers report problems in one line. The steps themselves run
against real Sonarr and Jellyfin in CI (scripts/ci-core-up.sh)."""
import io
import os
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ElementTree
from unittest import mock
from contextlib import redirect_stdout

from corner import REPO_ROOT, setupkit
from corner import setupkit as kit
from corner.modules import scan
from corner.render import plan, render
from corner.site import load_site, read_env

from .helpers import TempTree

MODULES = REPO_ROOT / "modules"
PATHS = [REPO_ROOT / "core", MODULES]


class SeriesModuleTests(TempTree):
    def site_with_series(self, extra=""):
        return load_site(self.write("data/site.toml", f'''
            [site]
            name = "T"
            data_dir = "{self.root / 'data'}"
            [core]
            media_dir = "{self.root / 'media'}"
            [modules.series]
            {extra}
        '''))

    def test_scans_clean(self):
        mods, broken = scan([MODULES])
        self.assertNotIn("series", broken)
        series = mods["series"]
        self.assertEqual([s["id"] for s in series.setup], ["sign-in", "sonarr", "jellyfin"])
        self.assertEqual([s["id"] for s in series.setup if s.get("before_start")], ["sign-in"])
        self.assertFalse(any(s.get("root") or s.get("interactive") for s in series.setup))
        for step in series.setup:
            subprocess.run([sys.executable, "-m", "py_compile", str(series.path / step["run"])], check=True)

    def test_renders_with_defaults_and_makes_the_key(self):
        site = self.site_with_series()
        ordered, values = plan(site, PATHS)
        self.assertEqual([m.id for m in ordered][-1], "series")
        self.assertEqual((values["series"]["port"], values["series"]["quality"]), (8989, "1080p"))
        render(site, PATHS)
        corner_env = read_env(self.root / "data" / "corner.env")
        self.assertEqual(corner_env["CORNER_SERIES__PORT"], "8989")
        self.assertIn("series", corner_env["COMPOSE_PROFILES"].split(","))
        key = read_env(self.root / "data" / ".env")["CORNER_SERIES__API_KEY"]
        self.assertRegex(key, r"^[0-9a-f]{32}$")
        self.assertNotIn(key, (self.root / "data" / "corner.env").read_text())

    def test_quality_is_checked(self):
        site = self.site_with_series('quality = "4k"')
        with self.assertRaisesRegex(Exception, "must be one of 1080p, 720p"):
            plan(site, PATHS)


class OpenAtHomeTests(TempTree):
    """Off until an admin turns it on in the hub, then never touched again (T-046)."""
    LINE = "<AuthenticationRequired>DisabledForLocalAddresses</AuthenticationRequired>"

    def test_a_new_install_starts_without_a_login(self):
        path = self.root / "apps/series/config.xml"
        self.assertTrue(kit.open_at_home(path))
        self.assertEqual(ElementTree.parse(path).getroot().findtext("AuthenticationRequired"), "DisabledForLocalAddresses")
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertFalse(kit.open_at_home(path))

    def test_an_existing_one_keeps_everything_else(self):
        path = self.write("config.xml", "<Config>\n  <ApiKey>k</ApiKey>\n  <Theme>dark</Theme>\n</Config>")
        path.chmod(0o644)
        self.assertTrue(kit.open_at_home(path))
        root = ElementTree.parse(path).getroot()
        self.assertEqual([(e.tag, e.text) for e in root], [("ApiKey", "k"), ("Theme", "dark"), ("AuthenticationRequired", "DisabledForLocalAddresses")])
        self.assertEqual(path.stat().st_mode & 0o777, 0o644)
        self.assertEqual([p.name for p in path.parent.glob("config.xml*")], ["config.xml"])

    def test_what_the_admin_chose_stays(self):
        path = self.write("config.xml", "<Config>\n  <AuthenticationRequired>Enabled</AuthenticationRequired>\n</Config>")
        before = path.read_text()
        self.assertFalse(kit.open_at_home(path))
        self.assertEqual(path.read_text(), before)

    def test_a_file_it_cant_read_is_left_alone(self):
        path = self.write("config.xml", "<Conf")
        with redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
            kit.open_at_home(path)
        self.assertEqual(path.read_text(), "<Conf")


class JellyfinWaitTests(unittest.TestCase):
    """Docker can call Jellyfin healthy while it still loads (T-042: right after a restore)."""

    def ask(self, *answers):
        left, asked = list(answers), []

        def request(method, url, headers=None):
            asked.append(url)
            answer = left.pop(0)
            if answer:
                raise answer
        env = {"CORNER_MODULE": "x", "CORNER_CORE__JELLYFIN_API_KEY": "k", "CORNER_CORE__JELLYFIN_PORT": "1234"}
        real = kit.wait_until
        with mock.patch.dict(os.environ, env), mock.patch.object(kit, "request", request), \
                mock.patch.object(kit, "wait_until", lambda check, what: real(check, what, sleep=lambda s: None)):
            return kit.jellyfin(), len(asked)

    def test_waits_while_it_loads(self):
        loading = kit.HttpError(503, "loading")
        self.assertEqual(self.ask(loading, ConnectionRefusedError(), None), (("http://127.0.0.1:1234", "k"), 3))

    def test_a_refused_key_is_left_to_the_step(self):
        self.assertEqual(self.ask(kit.HttpError(401, "no"))[1], 1)


class KitErrorTests(unittest.TestCase):
    def test_plain_turns_arr_validation_json_into_a_line(self):
        err = setupkit.HttpError(400, '[\n  {"propertyName": "Path",\n   "errorMessage": "Folder \'/data/media/tv\' is not writable"}\n]')
        self.assertEqual(setupkit.plain(err), "HTTP 400: Folder '/data/media/tv' is not writable")
        self.assertEqual(setupkit.plain("a\n  b"), "a b")
        self.assertEqual(len(setupkit.plain("x" * 500)), 240)

    def run_step(self, body):
        code = "from corner import setupkit as kit\n" + body
        env = dict(os.environ, PYTHONPATH=str(REPO_ROOT / "cli"), CORNER_MODULE="t", CORNER_STEP="s")
        return subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=30)

    def test_app_errors_end_the_step_in_one_line(self):
        done = self.run_step('raise kit.HttpError(400, "[{\\"errorMessage\\": \\"bad\\"}]")')
        self.assertEqual((done.returncode, done.stdout, done.stderr), (1, "failed: HTTP 400: bad\n", ""))
        done = self.run_step('raise ConnectionRefusedError(111, "Connection refused")')
        self.assertEqual(done.stdout, "failed: [Errno 111] Connection refused\n")

    def test_outside_a_step_errors_keep_their_traceback(self):
        # The corner CLI imports setupkit (via jellyfin.py); its own errors stay loud.
        code = "import corner.cli\nfrom corner import setupkit\nraise OSError('disk')"
        env = {k: v for k, v in os.environ.items() if k != "CORNER_STEP"}
        env["PYTHONPATH"] = str(REPO_ROOT / "cli")
        done = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=30)
        self.assertIn("Traceback", done.stderr)
        self.assertEqual(done.stdout, "")

    def test_long_arr_answers_are_parsed_whole(self):
        body = "[" + ",".join('{"propertyName": "Path", "errorMessage": "msg %d", "attemptedValue": "%s"}' % (i, "x" * 200)
                             for i in range(3)) + "]"
        self.assertEqual(setupkit.plain(setupkit.HttpError(400, body)), "HTTP 400: msg 0; msg 1; msg 2")

    def test_bugs_keep_their_traceback(self):
        done = self.run_step("1 / 0")
        self.assertEqual(done.returncode, 1)
        self.assertIn("ZeroDivisionError", done.stderr)

    def test_a_refused_key_fails_at_once(self):
        def refuse():
            raise setupkit.HttpError(401, "Unauthorized")
        with self.assertRaises(SystemExit) as cm, redirect_stdout(io.StringIO()) as out:
            setupkit.wait_until(refuse, "Sonarr", sleep=lambda s: self.fail("waited"))
        self.assertEqual(cm.exception.code, 1)
        self.assertIn("refused corner's API key", out.getvalue())

    def test_not_up_yet_is_waited_for(self):
        calls = []
        def later():
            calls.append(1)
            if len(calls) < 3:
                raise setupkit.HttpError(503, "starting")
            return True
        self.assertTrue(setupkit.wait_until(later, "Sonarr", sleep=lambda s: None))
        self.assertEqual(len(calls), 3)


if __name__ == "__main__":
    unittest.main()
