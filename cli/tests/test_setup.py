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


class EnvRoundTripTests(TempTree):
    def test_values_corner_writes_come_back_unchanged(self):
        from corner.render import env_value
        for value in ["plain", "O'Brien's \"Media\" $HOME", "back\\slash $$ and ${VAR}", "it's"]:
            path = self.write("x.env", f"K={env_value(value)}\n")
            self.assertEqual(read_env(path)["K"], value, value)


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

    def test_each_step_sees_its_own_secrets_and_the_jellyfin_key_only(self):
        body = ('import os; e = os.environ; kit.done(" ".join(k for k in sorted(e) '
                'if k.startswith("CORNER_") and k.endswith(("SECRET", "PASSWORD", "API_KEY", "TOKEN"))))')
        self.module("a", '[[settings]]\nkey = "token"\ntype = "secret"\nlabel = "T"\n' + self.step("a", "one", body), compose=False)
        self.module("b", '[[settings]]\nkey = "secret"\ntype = "secret"\nlabel = "S"\n' + self.step("b", "one", body), compose=False)
        site = load_site(self.site("[modules.a]\n[modules.b]\n"))
        self.write("data/.env", "CORNER_A__TOKEN='a'\nCORNER_B__SECRET='b'\nCORNER_CORE__KUMA_PASSWORD='k'\n"
                                "CORNER_CORE__JELLYFIN_API_KEY='j'\nOTHER_TOKEN='x'\n")
        ordered, _ = plan(site, [self.mods])
        results = {r.module: r.message for r in run_steps(site, ordered, say=lambda line: None)}
        self.assertEqual(results["a"], "CORNER_A__TOKEN CORNER_CORE__JELLYFIN_API_KEY")
        self.assertEqual(results["b"], "CORNER_B__SECRET CORNER_CORE__JELLYFIN_API_KEY")

    def test_uses_brings_the_named_modules_secrets_only(self):
        body = ('import os; e = os.environ; kit.done(" ".join(k for k in sorted(e) '
                'if k.startswith("CORNER_") and k.endswith(("SECRET", "API_KEY", "TOKEN"))))')
        self.module("a", '[[settings]]\nkey = "token"\ntype = "secret"\nlabel = "T"\n', compose=False)
        self.module("c", '[[settings]]\nkey = "token"\ntype = "secret"\nlabel = "T"\n', compose=False)
        self.module("b", 'optional = ["a", "c"]\n' + self.step("b", "one", body, extra='uses = ["a"]'), compose=False)
        site = load_site(self.site("[modules.a]\n[modules.b]\n[modules.c]\n"))
        self.write("data/.env", "CORNER_A__TOKEN='a'\nCORNER_C__TOKEN='c'\nCORNER_CORE__JELLYFIN_API_KEY='j'\n")
        ordered, _ = plan(site, [self.mods])
        results = {r.module: r.message for r in run_steps(site, ordered, say=lambda line: None)}
        self.assertEqual(results["b"], "CORNER_A__TOKEN CORNER_CORE__JELLYFIN_API_KEY")   # a, not c

    def test_uses_must_name_a_required_or_optional_module(self):
        self.module("b", self.step("b", "one", "kit.done()", extra='uses = ["a"]'), compose=False)
        site = load_site(self.site("[modules.b]\n"))
        with self.assertRaises(CornerError) as cm:
            plan(site, [self.mods])
        self.assertIn("'uses' names 'a', which isn't in requires or optional", "\n".join(cm.exception.problems))

    def test_uses_never_reaches_cores_secrets(self):
        self.module("b", 'optional = ["core"]\n' + self.step("b", "one", "kit.done()", extra='uses = ["core"]'), compose=False)
        site = load_site(self.site("[modules.b]\n"))
        with self.assertRaises(CornerError) as cm:
            plan(site, [self.mods])
        self.assertIn("'uses' can't name core", "\n".join(cm.exception.problems))

    def test_before_start_steps_run_in_their_own_phase(self):
        self.module("a", self.step("a", "early", 'kit.done("early")', extra="before_start = true")
                    + self.step("a", "late", 'kit.done("late")'), compose=False)
        site = load_site(self.site("[modules.a]\n"))
        ordered, _ = plan(site, [self.mods])
        early = run_steps(site, ordered, say=lambda line: None, before_start=True)
        late = run_steps(site, ordered, say=lambda line: None)
        self.assertEqual([r.step for r in early], ["early"])
        self.assertEqual([r.step for r in late], ["late"])

    def test_a_before_start_step_cant_ask(self):
        self.module("a", self.step("a", "early", "kit.done()", extra='before_start = true\ninteractive = "Press it."'), compose=False)
        site = load_site(self.site("[modules.a]\n"))
        with self.assertRaises(CornerError) as cm:
            plan(site, [self.mods])
        self.assertIn("can't be interactive", "\n".join(cm.exception.problems))

    def test_the_message_is_the_steps_last_line_even_after_warnings(self):
        self.module("a", self.step("a", "one", 'import sys; print("a warning", file=sys.stderr, flush=True); kit.skip("do this first")'), compose=False)
        results, said, _ = self.run_all("a")
        self.assertEqual(results[0].message, "do this first")
        self.assertIn("  a warning", said)

    def test_interactive_steps_need_a_terminal_and_get_it(self):
        self.module("a", self.step("a", "one", "kit.done()", extra='interactive = "Press the button on the TV."'), compose=False)
        site = load_site(self.site("[modules.a]\n"))
        ordered, _ = plan(site, [self.mods])
        said = []
        results = run_steps(site, ordered, say=said.append, has_terminal=lambda: False)
        self.assertEqual(results[0].state, "skipped")
        self.assertIn("terminal", results[0].message)
        calls = []
        def run(cmd, env, cwd, timeout, interactive=False):
            calls.append(interactive)
            return 0, []
        results = run_steps(site, ordered, say=said.append, run=run, has_terminal=lambda: True)
        self.assertEqual((calls, results[0].state), ([True], "done"))
        self.assertIn("setup a/one: Press the button on the TV.", said)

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
