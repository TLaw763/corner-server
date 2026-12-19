"""Setup steps, generated secrets and corner's Jellyfin API key (T-024, D-024)."""
import os
import socket
import subprocess
import sys
import time
import unittest
from pathlib import Path

from corner import REPO_ROOT
from corner.envfile import fill_generated
from corner.errors import CornerError
from corner.jellyfin import KEY_VAR, check_key, make_key, saved_key, set_login
from corner.modules import scan
from corner.render import plan, render
from corner.setup import run_steps
from corner.site import load_site, read_env

from .helpers import TempTree

STEP = '''
import os, sys
from corner import setupkit as kit
log = os.path.join(os.environ["LOG_DIR"], "log")
with open(log, "a") as fh:
    fh.write(os.environ["CORNER_MODULE"] + "/" + os.environ["CORNER_STEP"] + "\\n")
{body}
'''


class GeneratedSecretTests(TempTree):
    def test_generate_is_only_for_secrets_and_known_kinds(self):
        self.module("a", '''
            [[settings]]
            key = "api_key"
            type = "secret"
            label = "API key"
            generate = "words"
            [[settings]]
            key = "name"
            type = "string"
            label = "Name"
            generate = "token"
        ''', compose=False)
        mods, broken = scan([self.mods])
        self.assertIn("a", broken)
        text = " ".join(broken["a"])
        self.assertIn("'generate' must be one of token", text)
        self.assertIn("'generate' is only for secrets", text)

    def test_render_makes_a_required_generated_secret_once(self):
        self.module("app", '''
            [[settings]]
            key = "api_key"
            type = "secret"
            label = "API key"
            required = true
            generate = "token"
        ''')
        site = load_site(self.site("[modules.app]\n"))
        plan(site, [self.mods])   # a required generated secret isn't a missing answer
        render(site, [self.mods], self.root / "out")
        env = read_env(self.root / "data" / ".env")
        key = env["CORNER_APP__API_KEY"]
        self.assertRegex(key, r"^[0-9a-f]{32}$")
        self.assertEqual(os.stat(self.root / "data" / ".env").st_mode & 0o777, 0o600)
        render(site, [self.mods], self.root / "out")
        self.assertEqual(read_env(self.root / "data" / ".env")["CORNER_APP__API_KEY"], key)   # kept
        self.assertNotIn(key, (self.root / "out" / "corner.env").read_text())
        self.assertNotIn(key, (self.root / "out" / "hub" / "hub.json").read_text())

    def test_fill_keeps_other_lines(self):
        env = self.write("data/.env", "OTHER='x'\n")
        self.module("app", '''
            [[settings]]
            key = "api_key"
            type = "secret"
            label = "API key"
            generate = "token"
        ''', compose=False)
        mods, _ = scan([self.mods])
        self.assertEqual(fill_generated(env, [mods["app"]]), ["CORNER_APP__API_KEY"])
        self.assertEqual(fill_generated(env, [mods["app"]]), [])
        self.assertEqual(read_env(env)["OTHER"], "x")


class SetupStepTests(TempTree):
    def setUp(self):
        super().setUp()
        self.logs = self.root / "logs"
        self.logs.mkdir()
        os.environ["LOG_DIR"] = str(self.logs)

    def tearDown(self):
        os.environ.pop("LOG_DIR", None)
        super().tearDown()

    def step(self, mid, sid, body, extra=""):
        self.write(f"modules/{mid}/setup/{sid}.py", STEP.format(body=body))
        return f'''
            [[setup]]
            id = "{sid}"
            run = "setup/{sid}.py"
            {extra}
        '''

    def run_all(self, *mids):
        site = load_site(self.site("".join(f"[modules.{m}]\n" for m in mids)))
        self.write("data/.env", "CORNER_B__SECRET='s3'\n")
        ordered, _ = plan(site, [self.mods])
        said = []
        return run_steps(site, ordered, say=said.append), said, (self.logs / "log").read_text().split() if (self.logs / "log").exists() else []

    def test_order_env_and_results(self):
        self.module("a", self.step("a", "one", 'kit.done("a one done")') + self.step("a", "two", 'kit.say("detail"); kit.done()'), compose=False)
        self.module("b", 'requires = ["a"]\n' + self.step("b", "one", 'kit.done("secret " + str(kit.setting("secret") == "s3"))'), compose=False)
        results, said, log = self.run_all("b", "a")
        self.assertEqual(log, ["a/one", "a/two", "b/one"])   # dependency order, then module.toml order
        self.assertEqual([(r.module, r.step, r.state) for r in results],
                         [("a", "one", "done"), ("a", "two", "done"), ("b", "one", "done")])
        self.assertIn("setup a/one: a one done", said)
        self.assertIn("  detail", said)
        self.assertEqual(results[2].message, "secret True")   # .env reaches the step

    def test_skip_and_fail_stop_that_module_only(self):
        self.module("a", self.step("a", "one", 'kit.skip("needs the owner first")') + self.step("a", "two", "kit.done()"), compose=False)
        self.module("b", self.step("b", "one", 'raise SystemExit("boom")') + self.step("b", "two", "kit.done()"), compose=False)
        self.module("c", self.step("c", "one", "kit.done()"), compose=False)
        results, said, log = self.run_all("a", "b", "c")
        self.assertEqual(log, ["a/one", "b/one", "c/one"])
        self.assertEqual([(r.module, r.step, r.state) for r in results],
                         [("a", "one", "skipped"), ("b", "one", "failed"), ("c", "one", "done")])
        self.assertEqual(results[1].message, "boom")
        self.assertIn("setup a/one: skipped: needs the owner first", said)

    def test_root_steps_never_run(self):
        self.module("a", self.step("a", "one", "kit.done()", extra="root = true"), compose=False)
        results, said, log = self.run_all("a")
        self.assertEqual(log, [])
        self.assertEqual(results[0].state, "skipped")
        self.assertIn("root", results[0].message)

    def test_jellyfin_without_a_key_skips(self):
        self.module("a", self.step("a", "one", "kit.jellyfin(); kit.done()"), compose=False)
        results, _, _ = self.run_all("a")
        self.assertEqual(results[0].state, "skipped")
        self.assertIn("corner logins set jellyfin", results[0].message)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class JellyfinKeyTests(TempTree):
    """Against scripts/fake-jellyfin.py; the real Jellyfin is checked in CI's core job."""

    @classmethod
    def setUpClass(cls):
        cls.port = free_port()
        cls.proc = subprocess.Popen([sys.executable, "-I", str(REPO_ROOT / "scripts" / "fake-jellyfin.py")],
                                    env={"PORT": str(cls.port), "PATH": os.environ.get("PATH", "")})
        cls.base = f"http://127.0.0.1:{cls.port}"
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", cls.port), 0.2).close()
                break
            except OSError:
                time.sleep(0.05)

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait()

    def test_makes_one_key_and_reuses_it(self):
        key = make_key(self.base, "ci", "ci-pass")
        self.assertTrue(check_key(self.base, key))
        self.assertEqual(make_key(self.base, "ci", "ci-pass"), key)   # no second "corner" key

    def test_refusals_in_plain_words(self):
        with self.assertRaisesRegex(CornerError, "wrong"):
            make_key(self.base, "ci", "nope")
        with self.assertRaisesRegex(CornerError, "isn't a Jellyfin admin"):
            make_key(self.base, "viewer", "viewer-pass")
        with self.assertRaisesRegex(CornerError, "both"):
            make_key(self.base, "ci", "")
        self.assertFalse(check_key(self.base, "f" * 32))
        with self.assertRaisesRegex(CornerError, "can't reach Jellyfin"):
            check_key(f"http://127.0.0.1:{free_port()}", "x")

    def test_saves_only_the_key(self):
        site = load_site(self.site())
        (self.root / "data").mkdir(exist_ok=True)
        key = set_login(site, self.base, "ci", "ci-pass")
        text = (self.root / "data" / ".env").read_text()
        self.assertIn(f"{KEY_VAR}='{key}'", text)
        self.assertNotIn("ci-pass", text)
        self.assertEqual(saved_key(self.root / "data"), key)
        self.assertEqual(os.stat(self.root / "data" / ".env").st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()
