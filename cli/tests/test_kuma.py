"""Uptime Kuma without its setup screens (T-033), with a fake Kuma."""
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from corner import kuma
from corner.errors import CornerError
from corner.site import read_env


class FakeKuma:
    """Answers the script's actions like Kuma would."""

    def __init__(self, account=None, two_fa=False, down=False):
        self.account = account          # (user, password) or None = needs setup
        self.two_fa = two_fa
        self.down = down
        self.calls = []

    def __call__(self, stack, text):
        args = __import__("json").loads(text.split("const ARGS = ", 1)[1].split(";\n", 1)[0])
        self.calls.append(args)
        if self.down:
            return {"ok": False, "error": "can't connect to Kuma: refused"}
        need = self.account is None
        if args["action"] == "check":
            return {"ok": True, "needSetup": need}
        if need and args["action"] == "setup":
            self.account = (args["user"], args["password"])
            return {"ok": True, "needSetup": True, "created": True}
        if need:
            return {"ok": False, "needSetup": True, "error": "Kuma has no account yet"}
        good = (args["user"], args["password"]) == self.account
        if good and self.two_fa:
            return {"ok": True, "needSetup": False, "loginOk": False, "tokenRequired": True}
        return {"ok": True, "needSetup": False, "loginOk": good, "tokenRequired": False}


class KumaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name)
        self.env = self.data / ".env"
        self.env.write_text("# secrets\nCORNER_WEB__TOKEN=abc\n")
        os.chmod(self.env, 0o600)
        self.site = SimpleNamespace(data_dir=self.data)
        self.said = []

    def tearDown(self):
        self.tmp.cleanup()

    def ensure(self, fake):
        return kuma.ensure(self.site, None, say=self.said.append, run_node=fake, make_password=lambda: "Gen3rated-pw")

    def test_fresh_kuma_gets_an_admin_saved_in_env_first(self):
        fake = FakeKuma()
        self.assertEqual(self.ensure(fake), "created")
        self.assertEqual(fake.account, ("admin", "Gen3rated-pw"))
        env = read_env(self.env)
        self.assertEqual(env[kuma.PASSWORD_KEY], "Gen3rated-pw")
        self.assertEqual(env["CORNER_WEB__TOKEN"], "abc")          # other secrets kept
        self.assertEqual(self.env.stat().st_mode & 0o777, 0o600)    # still owner-only
        self.assertTrue(any("made its admin login" in s for s in self.said))
        self.assertFalse(any("Gen3rated-pw" in s for s in self.said))  # never printed by up

    def test_second_run_changes_nothing(self):
        fake = FakeKuma()
        self.ensure(fake)
        before = self.env.read_text()
        self.said.clear()
        self.assertEqual(self.ensure(fake), "ok")
        self.assertEqual(self.env.read_text(), before)
        self.assertEqual(self.said, [])

    def test_account_made_by_hand_is_left_alone(self):
        fake = FakeKuma(account=("diego", "own-password"))
        self.assertEqual(self.ensure(fake), "manual")
        self.assertEqual(fake.account, ("diego", "own-password"))
        self.assertNotIn(kuma.PASSWORD_KEY, read_env(self.env))
        self.assertTrue(any("corner logins set kuma" in s for s in self.said))

    def test_saved_login_that_stopped_working_is_reported(self):
        kuma.set_env(self.env, {kuma.USER_KEY: "admin", kuma.PASSWORD_KEY: "old"})
        self.assertEqual(self.ensure(FakeKuma(account=("admin", "new"))), "wrong")
        self.assertTrue(any("doesn't work any more" in s for s in self.said))

    def test_kuma_down_is_a_warning_not_a_failure(self):
        self.assertEqual(self.ensure(FakeKuma(down=True)), "failed")
        self.assertTrue(self.said[0].startswith("warn: Uptime Kuma"))
        self.assertNotIn(kuma.PASSWORD_KEY, read_env(self.env))

    def test_set_login_checks_with_kuma_before_saving(self):
        fake = FakeKuma(account=("diego", "own pass $x"))
        with self.assertRaises(CornerError):
            kuma.set_login(self.site, None, "diego", "wrong", run_node=fake)
        self.assertNotIn(kuma.PASSWORD_KEY, read_env(self.env))
        kuma.set_login(self.site, None, "diego", "own pass $x", run_node=fake)
        self.assertEqual(kuma.saved_login(self.data), ("diego", "own pass $x"))
        # Saved single-quoted, so Compose reads $ and spaces literally.
        self.assertIn(f"{kuma.PASSWORD_KEY}='own pass $x'", self.env.read_text())

    def test_set_login_refuses_2fa_and_quotes(self):
        with self.assertRaises(CornerError) as ctx:
            kuma.set_login(self.site, None, "diego", "pw", run_node=FakeKuma(account=("diego", "pw"), two_fa=True))
        self.assertIn("2FA", ctx.exception.problems[0])
        with self.assertRaises(CornerError):
            kuma.set_login(self.site, None, "diego", "it's", run_node=FakeKuma(account=("diego", "it's")))

    def test_script_carries_the_login_as_data_not_code(self):
        text = kuma.script("login", "a\"b", "x\");process.exit(9);//")
        self.assertIn('"user": "a\\"b"', text)
        self.assertNotIn('x");process', text.split("const ARGS = ")[1].split(";\n")[0].replace('\\"', ""))


class LoginsWordsTests(unittest.TestCase):
    def test_every_documented_form(self):
        from corner.cli import logins_words
        for words, want in [([], ("list", None)), (["kuma"], ("list", "kuma")), (["show", "kuma"], ("show", "kuma")),
                            (["show"], ("show", "kuma")), (["set", "kuma"], ("set", "kuma")), (["set"], ("set", "kuma")),
                            (["jellyfin"], ("list", "jellyfin")), (["show", "jellyfin"], ("show", "jellyfin")),
                            (["set", "jellyfin"], ("set", "jellyfin")),
                            (["seerr"], ("list", "seerr")), (["set", "seerr"], ("set", "seerr"))]:
            self.assertEqual(logins_words(words), want, words)
        for bad in (["nope"], ["show", "set"], ["set", "kuma", "x"], ["kuma", "jellyfin"], ["seerr", "kuma"]):
            with self.assertRaises(CornerError):
                logins_words(bad)


class LoginLineTests(unittest.TestCase):
    url, login = "http://brook.local:3001/", ("admin", "S3cret-pw")

    def line(self, **kw):
        from corner.cli import login_line
        return login_line(self.url, self.login, **kw)

    def test_password_hidden_unless_shown_by_name(self):
        for works in (None, True):
            line = self.line(reveal=False, works=works)
            self.assertNotIn("S3cret-pw", line)
            self.assertIn("corner logins show kuma", line)
        self.assertIn("password S3cret-pw", self.line(reveal=True))

    def test_check_says_the_login_works(self):
        self.assertIn("login works", self.line(reveal=False, works=True))
        self.assertNotIn("login works", self.line(reveal=False))


if __name__ == "__main__":
    unittest.main()


class JellyfinLoginLineTests(unittest.TestCase):
    def test_no_key_is_information_in_the_list_and_an_error_when_asked(self):
        import io, tempfile
        from contextlib import redirect_stdout
        from types import SimpleNamespace
        from corner.cli import jellyfin_line, jellyfin_login
        with tempfile.TemporaryDirectory() as tmp:
            site = SimpleNamespace(data_dir=Path(tmp))
            with redirect_stdout(io.StringIO()) as out:
                self.assertEqual(jellyfin_login(site, "u", "http://127.0.0.1:1", "list", False, asked=False), 0)
                self.assertEqual(jellyfin_login(site, "u", "http://127.0.0.1:1", "list", False, asked=True), 1)
            self.assertIn("corner logins set jellyfin", out.getvalue())
            (Path(tmp) / ".env").write_text("CORNER_CORE__JELLYFIN_API_KEY='abc'\n")
            with redirect_stdout(io.StringIO()) as out:
                # Jellyfin not answering: a line and exit 1, not a crash.
                self.assertEqual(jellyfin_login(site, "u", "http://127.0.0.1:1", "list", True, asked=False), 1)
            self.assertIn("can't check the key", out.getvalue())
        self.assertNotIn("abc", jellyfin_line("u", "abc", reveal=False))
        self.assertIn("key abc", jellyfin_line("u", "abc", reveal=True))
