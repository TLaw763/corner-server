"""Unit tests for the corner CLI (D-005 layer 2). Run from the repo root:

    python3 -m unittest discover -s cli/tests -t cli
"""
import io
import os
import json
import tomllib
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from corner import REPO_ROOT, core_version, versions
from corner.cli import main
from corner.errors import CornerError
from corner.hubregistry import REGISTRY, render_registry, write_or_check
from corner.modules import discover, load_module
from corner.render import env_value, host_facts, plan, render
from corner.settings import env_name, flatten
from corner.site import load_site, read_env

from tests.helpers import TempTree

EXAMPLES = REPO_ROOT / "sites" / "examples"


class VersionTests(unittest.TestCase):
    def test_ranges(self):
        self.assertTrue(versions.satisfies("1.2.0", ">=1.0 <2.0"))
        self.assertFalse(versions.satisfies("2.0", ">=1.0 <2.0"))
        self.assertTrue(versions.satisfies("0.1.0", "=0.1"))
        self.assertTrue(versions.satisfies("0.1.0", "0.1.0"))

    def test_bad_range(self):
        for bad in ("", "~1.0", ">=1.x", None):
            with self.assertRaises(ValueError):
                versions.parse_range(bad)


class ModuleTests(TempTree):
    def test_valid_module_loads(self):
        folder = self.module("tv-samsung", '''
            provides = ["tv-control"]
            [[settings]]
            key = "tv.host"
            type = "host"
            label = "TV address"
            required = true
        ''')
        module = load_module(folder)
        self.assertEqual(module.id, "tv-samsung")
        self.assertEqual(list(module.schema), ["tv.host"])
        self.assertEqual(module.compose_file, (folder / "compose.yml").resolve())

    def test_reports_every_problem(self):
        folder = self.module("bad", '''
            colour = "red"
            [[settings]]
            key = "Bad Key"
            type = "colour"
            label = "x"
            [[settings]]
            key = "mode"
            type = "enum"
            label = "Mode"
            default = "c"
            validate = { choices = ["a", "b"] }
        ''')
        with self.assertRaises(CornerError) as ctx:
            load_module(folder)
        text = "\n".join(ctx.exception.problems)
        self.assertIn("unknown key 'colour'", text)
        self.assertIn("'key' must be lowercase", text)
        self.assertIn("'type' must be one of", text)
        self.assertIn("default must be one of a, b", text)

    def test_id_must_match_folder(self):
        folder = self.module("one")
        text = (folder / "module.toml").read_text().replace('id = "one"', 'id = "two"')
        (folder / "module.toml").write_text(text)
        with self.assertRaisesRegex(CornerError, "folder is 'one'"):
            load_module(folder)

    def test_secret_default_rejected(self):
        folder = self.module("s", '''
            [[settings]]
            key = "api.key"
            type = "secret"
            label = "Key"
            default = "abc"
        ''')
        with self.assertRaisesRegex(CornerError, "secret can't have a default"):
            load_module(folder)

    def test_missing_files(self):
        folder = self.module("m", '''
            [[setup]]
            id = "pair"
            run = "setup/10_pair.py"
        ''', compose=False)
        (folder / "module.toml").write_text((folder / "module.toml").read_text()
                                            + '\n[compose]\nfile = "nope.yml"\n')
        with self.assertRaises(CornerError) as ctx:
            load_module(folder)
        text = "\n".join(ctx.exception.problems)
        self.assertIn("'nope.yml' not found", text)
        self.assertIn("'setup/10_pair.py' not found", text)

    def test_compose_file_must_stay_in_folder(self):
        folder = self.module("m", compose=False)
        self.write("modules/outside.yml", "services: {}\n")
        (folder / "module.toml").write_text((folder / "module.toml").read_text()
                                            + '\n[compose]\nfile = "../outside.yml"\n')
        with self.assertRaisesRegex(CornerError, "inside the module folder"):
            load_module(folder)

    def test_port_reference_must_name_a_setting(self):
        folder = self.module("m", compose=False, extra='''
            [compose]
            ports = ["{web.port}"]
        ''')
        with self.assertRaisesRegex(CornerError, "unknown setting"):
            load_module(folder)

    def test_bad_validate_rules_are_problems_not_crashes(self):
        for rules in ('{ min = "1" }', '["x"]', '{ pattern = "(" }', '{ choices = 5 }'):
            with self.subTest(rules=rules):
                folder = self.module("v", f'''
                    [[settings]]
                    key = "n"
                    type = "int"
                    label = "N"
                    default = 5
                    validate = {rules}
                ''')
                with self.assertRaises(CornerError):
                    load_module(folder)

    def test_keys_that_share_an_env_name_clash(self):
        folder = self.module("col", '''
            [[settings]]
            key = "tv.host"
            type = "string"
            label = "A"
            [[settings]]
            key = "tv_host"
            type = "string"
            label = "B"
        ''')
        with self.assertRaisesRegex(CornerError, "same environment variable"):
            load_module(folder)

    def test_port_reference_must_be_a_number_setting(self):
        folder = self.module("m", compose=False, extra='''
            [[settings]]
            key = "web.host"
            type = "string"
            label = "Host"
            [compose]
            ports = ["{web.host}"]
        ''')
        with self.assertRaisesRegex(CornerError, "type port or int"):
            load_module(folder)

    def test_discover_skips_folders_without_module_toml(self):
        self.module("a")
        (self.mods / "notes").mkdir()
        self.assertEqual(sorted(discover([self.mods, self.root / "missing"])), ["a"])


class HubPartTests(TempTree):
    def test_entry_must_exist_and_be_typescript(self):
        folder = self.module("m", '[hub]\nentry = "hub/index.tsx"\n')
        with self.assertRaisesRegex(CornerError, "entry 'hub/index.tsx' not found"):
            load_module(folder)
        self.write("modules/m/hub/index.tsx", "export default {}\n")
        self.assertEqual(load_module(folder).hub["entry"], "hub/index.tsx")
        folder2 = self.module("n", '[hub]\nentry = "hub/index.js"\n')
        with self.assertRaisesRegex(CornerError, ".ts or .tsx"):
            load_module(folder2)

    def test_service_mode_needs_a_url(self):
        folder = self.module("svc", '[hub]\nmode = "service"\n')
        with self.assertRaisesRegex(CornerError, "'url' must look like"):
            load_module(folder)

    def test_registry_lists_only_modules_with_an_entry(self):
        self.module("b-mod", '[hub]\nentry = "hub/index.tsx"\n')
        self.write("modules/b-mod/hub/index.tsx", "export default {}\n")
        self.module("a-mod")
        registry_path = self.root / "hub" / "src" / "generated" / "registry.ts"
        text = render_registry(discover([self.mods]), registry_path)
        self.assertIn('import m0 from "../../../modules/b-mod/hub/index";', text)
        self.assertIn('  "b-mod": m0,', text)
        self.assertNotIn("a-mod", text)

    def test_write_then_check(self):
        registry_path = self.root / "gen" / "registry.ts"
        ok, _ = write_or_check(check=True, sources=[self.mods], registry_path=registry_path)
        self.assertFalse(ok)
        self.assertTrue(write_or_check(sources=[self.mods], registry_path=registry_path)[0])
        self.assertTrue(write_or_check(check=True, sources=[self.mods], registry_path=registry_path)[0])

    def test_committed_registry_is_current(self):
        ok, message = write_or_check(check=True)
        self.assertTrue(ok, message)
        self.assertTrue(REGISTRY.is_file())


class SettingsTests(unittest.TestCase):
    def test_env_name(self):
        self.assertEqual(env_name("tv-samsung", "tv.host"), "CORNER_TV_SAMSUNG__TV_HOST")

    def test_flatten_stops_at_declared_map(self):
        schema = {"tv.inputs": {"type": "map"}, "tv.host": {}}
        data = tomllib.loads('tv.host = "x"\ntv.inputs = { box = 1 }\n')
        self.assertEqual(flatten(data, schema), {"tv.host": "x", "tv.inputs": {"box": 1}})

    def test_env_value_quoting(self):
        self.assertEqual(env_value("plain"), "'plain'")
        self.assertEqual(env_value(True), "'true'")
        self.assertEqual(env_value(["a"]), "'[\"a\"]'")
        self.assertEqual(env_value("Sam's $X \"q\""), '"Sam\'s $$X \\"q\\""')
        with self.assertRaises(ValueError):
            env_value("two\nlines")


class SiteTests(TempTree):
    def test_enabled_and_disabled(self):
        self.module("a")
        self.module("b")
        site = load_site(self.site('''
            [modules.a]
            [modules.b]
            enabled = false
        '''))
        self.assertEqual(site.enabled, ["a"])
        self.assertIn("b", site.answers)
        self.assertEqual(site.compose_project, "corner")

    def test_bad_site(self):
        path = self.write("data/site.toml", '''
            [site]
            data_dir = "relative"
            compose_project = "Bad Name"
            [extras]
        ''')
        with self.assertRaises(CornerError) as ctx:
            load_site(path)
        text = "\n".join(ctx.exception.problems)
        for expected in ("'name' is required", "'data_dir' must be a full path",
                         "'compose_project' must be", "unknown table or key 'extras'"):
            self.assertIn(expected, text)

    def test_multiline_name_rejected(self):
        path = self.write("data/site.toml", '[site]\nname = """a\nb"""\n')
        with self.assertRaisesRegex(CornerError, "one line"):
            load_site(path)

    def test_read_env(self):
        path = self.write("data/.env", "# c\nA=1\nexport B='two'\nC=\"3\"\nnot a line\n")
        self.assertEqual(read_env(path), {"A": "1", "B": "two", "C": "3"})
        self.assertEqual(read_env(self.root / "none"), {})


class PlanTests(TempTree):
    def plan(self, modules_toml, **kw):
        site = load_site(self.site(modules_toml, **kw))
        return plan(site, [self.mods], version="0.1.0")

    def problems(self, modules_toml, **kw):
        with self.assertRaises(CornerError) as ctx:
            self.plan(modules_toml, **kw)
        return "\n".join(ctx.exception.problems)

    def test_order_follows_requires_and_provides(self):
        self.module("player", 'requires = ["media"]\noptional = ["extras"]\n')
        self.module("library", 'provides = ["media"]\n')
        self.module("extras")
        ordered, _ = self.plan("[modules.player]\n[modules.library]\n[modules.extras]\n")
        ids = [m.id for m in ordered]
        self.assertLess(ids.index("library"), ids.index("player"))
        self.assertLess(ids.index("extras"), ids.index("player"))

    def test_missing_requirement_names_the_fix(self):
        self.module("anime", 'requires = ["series"]\n')
        self.module("series")
        self.assertIn("turn on [modules.series]", self.problems("[modules.anime]\n"))

    def test_unknown_module(self):
        self.assertIn("'ghost' is turned on but not found", self.problems("[modules.ghost]\n"))

    def test_conflicts(self):
        self.module("a", 'conflicts = ["tv-control"]\n')
        self.module("b", 'provides = ["tv-control"]\n')
        self.assertIn("can't run together with 'b'", self.problems("[modules.a]\n[modules.b]\n"))

    def test_cycle(self):
        self.module("a", 'requires = ["b"]\n')
        self.module("b", 'requires = ["a"]\n')
        self.assertIn("loop", self.problems("[modules.a]\n[modules.b]\n"))

    def test_core_version(self):
        self.module("future", core=">=2.0")
        self.assertIn("needs core >=2.0", self.problems("[modules.future]\n"))

    def test_settings_defaults_when_and_errors(self):
        self.module("ps3", '''
            [[settings]]
            key = "connection"
            type = "enum"
            label = "How the PS3 connects"
            default = "lan"
            validate = { choices = ["lan", "direct"] }
            [[settings]]
            key = "direct.address"
            type = "host"
            label = "Direct link address"
            required = true
            when = { connection = "direct" }
            [[settings]]
            key = "port"
            type = "port"
            label = "Port"
            default = 38008
        ''')
        _, values = self.plan("[modules.ps3]\n")
        self.assertEqual(values["ps3"], {"connection": "lan", "port": 38008})
        text = self.problems('[modules.ps3]\nconnection = "direct"\nport = 70000\nextra = 1\n')
        self.assertIn("'direct.address' (Direct link address) is required", text)
        self.assertIn("'port' must be a port", text)
        self.assertIn("unknown setting 'extra'", text)

    def test_when_does_not_depend_on_declaration_order(self):
        settings = {
            "a": '[[settings]]\nkey = "a"\ntype = "string"\nlabel = "A"\ndefault = "on"\nwhen = { b = "x" }\n',
            "b": '[[settings]]\nkey = "b"\ntype = "string"\nlabel = "B"\ndefault = "x"\nwhen = { c = "y" }\n',
            "c": '[[settings]]\nkey = "c"\ntype = "string"\nlabel = "C"\ndefault = "n"\n',
        }
        for order in (("a", "b", "c"), ("c", "b", "a")):
            with self.subTest(order=order):
                self.module("w", "".join(settings[k] for k in order))
                _, values = self.plan("[modules.w]\n")
                self.assertEqual(values["w"], {"c": "n"})

    def test_broken_module_only_blocks_sites_that_use_it(self):
        self.module("good")
        self.module("bad", 'colour = "red"\n')
        ordered, _ = self.plan("[modules.good]\n")
        self.assertEqual([m.id for m in ordered], ["good"])
        self.assertIn("unknown key 'colour'", self.problems("[modules.good]\n[modules.bad]\n"))

    def test_secrets_come_from_env_only(self):
        self.module("arr", '''
            [[settings]]
            key = "api.key"
            type = "secret"
            label = "API key"
            required = true
        ''')
        self.assertIn("set CORNER_ARR__API_KEY in .env", self.problems("[modules.arr]\n"))
        text = self.problems('[modules.arr]\napi.key = "leak"\n')
        self.assertIn("is a secret: put it in .env", text)
        self.write("data/.env", "CORNER_ARR__API_KEY=s3cret\n")
        _, values = self.plan("[modules.arr]\n")
        self.assertEqual(values["arr"], {})

    def test_port_clash(self):
        for mid in ("a", "b"):
            self.module(mid, '''
                [[settings]]
                key = "port"
                type = "port"
                label = "Port"
                default = 8080
            ''', compose=False)
            folder = self.mods / mid
            (folder / "module.toml").write_text((folder / "module.toml").read_text()
                                                + '\n[compose]\nports = ["{port}"]\n')
        self.assertIn("port 8080 is already used by 'a'", self.problems("[modules.a]\n[modules.b]\n"))
        self.plan('[modules.a]\n[modules.b]\nport = 8081\n')


class RenderTests(TempTree):
    def test_render_writes_three_files_without_secrets(self):
        self.module("web", '''
            [[settings]]
            key = "title"
            type = "string"
            label = "Title"
            default = "Hi"
            [[settings]]
            key = "token"
            type = "secret"
            label = "Token"
        ''')
        self.module("noop", compose=False)
        self.write("data/.env", "CORNER_WEB__TOKEN=topsecret\n")
        site = load_site(self.site("[modules.web]\n[modules.noop]\n", name="Home"))
        out = self.root / "out"
        written = render(site, [self.mods], out)
        self.assertEqual(sorted(written), ["compose.generated.yml", "corner.env", "hub/hub.json"])
        for path in written.values():
            self.assertNotIn("topsecret", path.read_text())
        env = (out / "corner.env").read_text()
        self.assertIn("COMPOSE_PROFILES=noop,web\n", env)
        self.assertIn("CORNER_WEB__TITLE='Hi'\n", env)
        compose = (out / "compose.generated.yml").read_text()
        self.assertIn(json.dumps(str(self.mods.resolve() / "web" / "compose.yml")), compose)
        self.assertNotIn("noop", compose.split("include:")[1])
        self.assertIn(json.dumps(str(self.root / "data" / ".env")), compose)
        hub = json.loads((out / "hub" / "hub.json").read_text())
        self.assertEqual([m["id"] for m in hub["modules"]], ["noop", "web"])
        # site.toml order (D-023); the machine's name for the admin page (T-023)
        self.assertEqual(hub["site"], {"name": "Home", "hostname": host_facts()["hostname"], "dock": ["web", "noop"]})
        self.assertEqual(hub["modules"][1]["settings"], {"title": "Hi"})
        self.assertEqual(hub["core"], core_version())

    def test_nothing_written_on_error(self):
        self.module("web", 'requires = ["db"]\n')
        site = load_site(self.site("[modules.web]\n"))
        out = self.root / "out"
        with self.assertRaises(CornerError):
            render(site, [self.mods], out)
        self.assertFalse(out.exists())

    def test_relative_out_dir_becomes_absolute(self):
        import os
        self.module("web")
        site = load_site(self.site("[modules.web]\n"))
        cwd = os.getcwd()
        os.chdir(self.root)
        try:
            written = render(site, [self.mods], Path("rel-out"))
        finally:
            os.chdir(cwd)
        compose = written["compose.generated.yml"].read_text()
        self.assertIn(json.dumps(str(self.root.resolve() / "rel-out" / "corner.env")), compose)

    def test_env_file_always_listed_and_created(self):
        self.module("web")
        site = load_site(self.site("[modules.web]\n"))
        env = self.root / "data" / ".env"
        self.assertFalse(env.exists())
        written = render(site, [self.mods], self.root / "out")
        self.assertTrue(env.exists())
        self.assertEqual(env.stat().st_mode & 0o777, 0o600)
        self.assertIn(json.dumps(str(env)), written["compose.generated.yml"].read_text())

    def test_missing_data_dir_is_a_problem(self):
        self.module("web")
        path = self.write("site.toml", f'[site]\nname = "x"\ndata_dir = "{self.root / "nope"}"\nmodule_paths = ["modules"]\n[modules.web]\n')
        with self.assertRaisesRegex(CornerError, "doesn't exist"):
            render(load_site(path), [self.mods], self.root / "out")
        self.assertFalse((self.root / "out").exists())

    def test_no_modules(self):
        site = load_site(self.site(""))
        written = render(site, [self.mods], self.root / "out")
        self.assertIn("services: {}", written["compose.generated.yml"].read_text())


class ExampleSiteTests(unittest.TestCase):
    """The committed example sites and the repo's own modules must always check out."""

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_examples_check(self):
        for site in sorted(EXAMPLES.glob("*/site.toml")):
            code, out, err = self.run_cli("check", "--site", str(site))
            self.assertEqual(code, 0, f"{site}: {err}")

    def test_two_modules_render(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            code, _, err = self.run_cli("render", "--site", str(EXAMPLES / "two-modules/site.toml"), "--out", tmp)
            self.assertEqual(code, 0, err)
            hub = json.loads(Path(tmp, "hub", "hub.json").read_text())
            # The core services come first and are always on (T-020).
            self.assertEqual([m["id"] for m in hub["modules"]], ["core", "example-web", "example-worker", "imac"])
            self.assertEqual(hub["modules"][0]["settings"]["hub_port"], 80)
            env = Path(tmp, "corner.env").read_text()
            self.assertIn("COMPOSE_PROFILES=core,example-web,example-worker,imac\n", env)
            self.assertIn(f"CORNER_RENDERED='{Path(tmp).resolve()}'\n", env)
            self.assertIn(f"CORNER_UID={os.getuid()}\n", env)
            services = json.loads(Path(tmp, "homepage", "services.yaml").read_text().split("\n", 1)[1])
            tiles = [next(iter(t)) for t in services[0]["Sam's corner $HOME"]]
            self.assertEqual(tiles, ["Hub", "Jellyfin", "Uptime Kuma"])

    def test_repo_modules_load(self):
        code, out, err = self.run_cli("modules")
        self.assertEqual(code, 0, err)
        self.assertIn("imac", out)

    def test_cli_reports_problems(self):
        code, _, err = self.run_cli("check", "--site", "/nonexistent/site.toml")
        self.assertEqual(code, 1)
        self.assertIn("missing", err)


if __name__ == "__main__":
    unittest.main()
