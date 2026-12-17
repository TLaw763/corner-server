"""Tests for plugins: service modules installed at runtime (D-019, T-015).

Compose's JSON view comes from fixtures recorded with Docker Compose v5.8.1 on
brook (cli/tests/fixtures/compose-*.json; @MODULE@ and @DATA@ are filled in),
so these run without Docker. CI runs the real thing (scripts/ci-plugin-install.sh).
"""
import io
import json
import os
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from corner import REPO_ROOT, install as install_mod
from corner.cli import main
from corner.compose_rules import check_compose, check_plugin, check_raw, referenced_vars
from corner.errors import CornerError
from corner.install import check_installed, extract_zip, install, remove
from corner.modules import load_module
from corner.render import render
from corner.site import load_site

from tests.helpers import TempTree

FIXTURES = Path(__file__).parent / "fixtures"
EXAMPLE = REPO_ROOT / "sites" / "examples" / "modules" / "example-plugin"

SERVICE_HUB = '''
[hub]
mode = "service"
url = "http://{mid}:{{web.port}}"
panels = [{{ id = "main", title = "Main", path = "/panel" }}]

[[settings]]
key = "web.port"
type = "port"
label = "Port inside the network"
default = 8080
'''


def fixture(name, module_dir, data_dir):
    text = (FIXTURES / f"compose-{name}.json").read_text(encoding="utf-8")
    return json.loads(text.replace("@MODULE@", str(module_dir)).replace("@DATA@", str(data_dir)))


def good_loader(module, *, data_dir, site_name, values, project):
    """What Compose says about a well-behaved plugin with one service named after it."""
    return {
        "name": project,
        "networks": {"default": {"name": f"{project}_default", "ipam": {}}},
        "services": {module.id: {
            "profiles": [module.id], "image": "x", "command": None, "networks": {"default": None},
            "volumes": [{"type": "bind", "source": str(module.path / "app"), "target": "/app",
                         "read_only": True, "bind": {}}],
        }},
    }


class ServiceContractTests(TempTree):
    def svc(self, mid="svc", extra="", hub=None):
        return self.module(mid, (hub if hub is not None else SERVICE_HUB.format(mid=mid)) + extra)

    def test_valid_service_module(self):
        module = load_module(self.svc())
        self.assertEqual(module.hub["mode"], "service")
        self.assertEqual(module.hub["panels"][0]["path"], "/panel")

    def test_builtin_only_parts_refused(self):
        folder = self.svc(extra='[db]\nmigrations = "migrations/"\n',
                          hub='[hub]\nmode = "service"\nurl = "http://svc:80"\nentry = "hub/x.ts"\n'
                              'api_aliases = ["/api/x"]\n')
        with self.assertRaises(CornerError) as ctx:
            load_module(folder)
        text = "\n".join(ctx.exception.problems)
        self.assertIn("'entry' is only for built-in modules", text)
        self.assertIn("'api_aliases' is only for built-in modules", text)
        self.assertIn("[db] is only for built-in modules", text)

    def test_bad_urls(self):
        for url in ("https://svc:80", "http://svc", "http://svc:80/path", "http://Svc:80",
                    "http://svc:99999", "http://svc:{nope}", "http://user@svc:80"):
            with self.subTest(url=url):
                folder = self.module("u", f'[hub]\nmode = "service"\nurl = "{url}"\n')
                with self.assertRaises(CornerError):
                    load_module(folder)

    def test_url_port_must_name_a_number_setting(self):
        folder = self.module("u", '[hub]\nmode = "service"\nurl = "http://u:{name}"\n'
                                  '[[settings]]\nkey = "name"\ntype = "string"\nlabel = "Name"\n')
        with self.assertRaisesRegex(CornerError, "type port or int"):
            load_module(folder)

    def test_bad_panels(self):
        hub = '''[hub]
mode = "service"
url = "http://p:80"
panels = [
  { id = "a", title = "A", path = "/a" },
  { id = "a", title = "A again", path = "/b" },
  { id = "c", title = "", path = "/c" },
  { id = "d", title = "D", path = "//evil.example/x" },
  { id = "e", title = "E", path = "http://evil.example/" },
  { id = "f", title = "F", path = "/../hub" },
  { id = "g", title = "G", path = "/g", extra = 1 },
]
'''
        with self.assertRaises(CornerError) as ctx:
            load_module(self.module("p", hub))
        text = "\n".join(ctx.exception.problems)
        self.assertIn("duplicate id 'a'", text)
        self.assertIn("panel 3", text)
        for n in (4, 5, 6):
            self.assertIn(f"panel {n}: 'path' must start with /", text)
        self.assertIn("unknown key 'extra'", text)

    def test_service_keys_refused_in_builtin_mode(self):
        folder = self.module("b", '[hub]\nurl = "http://b:80"\npanels = []\n')
        with self.assertRaisesRegex(CornerError, "only for mode = \"service\""):
            load_module(folder)

    def test_unknown_mode(self):
        with self.assertRaisesRegex(CornerError, "'mode' must be"):
            load_module(self.module("b", '[hub]\nmode = "iframe"\n'))

    def test_example_plugin_loads(self):
        self.assertEqual(load_module(EXAMPLE).hub["url"], "http://example-plugin:8080")


class RenderServiceTests(TempTree):
    def test_hub_json_carries_mode_url_and_panels(self):
        self.svc_folder = self.module("svc", SERVICE_HUB.format(mid="svc"))
        self.module("web", '[hub]\nentry = "hub/index.ts"\n')
        self.write("modules/web/hub/index.ts", "export default {}\n")
        site = load_site(self.site('[modules.svc]\nweb.port = 9000\n[modules.web]\n'))
        render(site, [self.mods])
        hub = {m["id"]: m["hub"] for m in json.loads((self.root / "data" / "hub.json").read_text())["modules"]}
        self.assertEqual(hub["svc"], {"mode": "service", "url": "http://svc:9000",
                                      "panels": [{"id": "main", "title": "Main", "path": "/panel"}]})
        self.assertEqual(hub["web"], {"mode": "builtin", "entry": "hub/index.ts", "api_aliases": []})


class ComposeRulesTests(TempTree):
    def setUp(self):
        super().setUp()
        self.data = self.root / "data"

    def test_example_plugin_passes(self):
        module = load_module(EXAMPLE)
        config = fixture("example-plugin", EXAMPLE, self.data)
        self.assertEqual(check_compose(module, config, data_dir=self.data,
                                       project="corner-check-example-plugin", allowed_ports=set()), [])
        self.assertEqual(check_raw(module, (EXAMPLE / "compose.yml").read_text()), [])

    def test_bad_plugin_refused_for_each_reason(self):
        folder = self.module("bad", '[compose]\nports = [8099]\n', compose=False)
        module = load_module(folder)
        config = fixture("bad", folder, self.data)
        text = "\n".join(check_compose(module, config, data_dir=self.data,
                                       project="corner-check-bad", allowed_ports={8099}))
        for expected in ("'build' isn't allowed", "'cap_add' isn't allowed", "'container_name' isn't allowed",
                         "'network_mode' isn't allowed", "'privileged' isn't allowed", "Docker socket",
                         "'/app' from the module folder must be read-only",
                         f"not a folder inside it ({self.data}/bad/sub)",
                         "volume 'ext': 'external' isn't allowed", "could reach another app's data",
                         "publishes port 9000", "publishes port 9001"):
            self.assertIn(expected, text)
        self.assertNotIn("publishes port 8099", text)
        self.assertNotIn(f"'{self.data}/bad' is outside", text)   # its own data folder is fine

    def test_bind_outside_and_url_host(self):
        module = load_module(self.module("p", SERVICE_HUB.format(mid="p").replace("http://p:", "http://other:")))
        config = good_loader(module, data_dir=self.data, site_name="x", values={}, project="pr")
        config["services"]["p"]["volumes"].append({"type": "bind", "source": "/etc", "target": "/e", "read_only": True})
        config["services"]["p"]["networks"]["evil"] = None
        config["networks"]["evil"] = {"name": "x", "external": True}
        config["secrets"] = {"s": {"file": "/etc/passwd"}}
        text = "\n".join(check_compose(module, config, data_dir=self.data, project="pr", allowed_ports=set()))
        self.assertIn("'/etc' is outside", text)
        self.assertIn("[hub] url names 'other'", text)
        self.assertIn("network 'evil'", text)
        self.assertIn("may only join the default network", text)
        self.assertIn("top-level 'secrets'", text)

    def test_raw_checks(self):
        module = load_module(self.module("my-app"))
        self.assertEqual(referenced_vars("a: $$HOME ${CORNER_DATA} $X"), {"CORNER_DATA", "X"})
        problems = check_raw(module, "include:\n  - x.yml\nservices:\n  a:\n    extends:\n      file: b.yml\n"
                                     "    env_file: /srv/corner/.env\n    environment:\n"
                                     "      A: ${CORNER_TV_SAMSUNG__PASSWORD}\n      B: ${CORNER_MY_APP__KEY}\n"
                                     "      C: $$literal\n      D: ${CORNER_SITE_NAME}\n")
        text = "\n".join(problems)
        self.assertIn("${CORNER_TV_SAMSUNG__PASSWORD}", text)
        self.assertNotIn("uses ${CORNER_MY_APP__KEY}", text)
        self.assertNotIn("uses ${CORNER_SITE_NAME}", text)
        self.assertIn("'include'", text)
        self.assertIn("'extends'", text)
        self.assertIn("'env_file'", text)

    def test_loader_gets_only_own_values_and_no_secrets(self):
        folder = self.module("p", SERVICE_HUB.format(mid="p") +
                             '[[settings]]\nkey = "token"\ntype = "secret"\nlabel = "Token"\n'
                             '[[settings]]\nkey = "need"\ntype = "string"\nlabel = "Need"\nrequired = true\n')
        seen = {}

        def loader(module, **kw):
            seen.update(kw)
            return good_loader(module, **kw)
        check_plugin(load_module(folder), data_dir=self.data, site_name="S", answers={}, loader=loader)
        self.assertEqual(seen["values"], {"web.port": 8080, "need": "x"})
        self.assertEqual(seen["project"], "corner-check-p")


class InstallTests(TempTree):
    """A site with no module_paths, so the only repo module is in self.repo."""

    def setUp(self):
        super().setUp()
        (self.root / "data").mkdir()
        self.site_path = self.write("data/site.toml", f'[site]\nname = "Test"\ndata_dir = "{self.root / "data"}"\n')
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.src = self.root / "src"

    def site(self):
        return load_site(self.site_path)

    def plugin(self, mid="weather", extra="", version="1.0.0", where=None):
        folder = (where or self.src) / mid
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "module.toml").write_text(
            f'id = "{mid}"\nname = "{mid}"\nversion = "{version}"\ncore = ">=0.1 <1.0"\n'
            f'summary = "Plugin {mid}."\n{extra}\n[compose]\nfile = "compose.yml"\n'
            + SERVICE_HUB.format(mid=mid), encoding="utf-8")
        (folder / "compose.yml").write_text(
            f'services:\n  {mid}:\n    image: x\n    profiles: ["{mid}"]\n', encoding="utf-8")
        return folder

    def run_install(self, source, **kw):
        return install(source, self.site(), [self.repo], loader=good_loader, **kw)

    def test_install_folder_then_render(self):
        lines = self.run_install(self.plugin())
        target = self.root / "data" / "modules" / "weather"
        self.assertTrue((target / "module.toml").is_file())
        self.assertIn("turn it on", lines[-1])
        self.assertEqual(list((self.root / "data" / "modules" / ".staging").iterdir()), [])

    def test_enable_appends_table_and_cli_finds_it(self):
        lines = self.run_install(self.plugin(), enable=True)
        self.assertIn("turned on", "\n".join(lines))
        self.assertTrue((self.root / "data" / "site.toml.bak").is_file())
        self.assertEqual(self.site().enabled, ["weather"])
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["check", "--site", str(self.site_path)]), 0)
            self.assertEqual(main(["modules", "--site", str(self.site_path)]), 0)
        self.assertIn("weather 1.0.0", out.getvalue())
        self.assertIn("(installed plugin)", out.getvalue())
        # Enabling again leaves the file alone.
        lines = self.run_install(self.plugin(version="1.1.0"), upgrade=True, enable=True)
        self.assertIn("already has [modules.weather]", "\n".join(lines))
        self.assertEqual(self.site_path.read_text().count("[modules.weather]"), 1)

    def test_upgrade_keeps_previous(self):
        self.run_install(self.plugin())
        with self.assertRaisesRegex(CornerError, "already installed; use --upgrade"):
            self.run_install(self.plugin(version="1.1.0"))
        self.run_install(self.plugin(version="1.1.0"), upgrade=True)
        base = self.root / "data" / "modules"
        self.assertIn('version = "1.1.0"', (base / "weather" / "module.toml").read_text())
        self.assertIn('version = "1.0.0"', (base / ".previous" / "weather" / "module.toml").read_text())

    def test_refusals(self):
        cases = {
            "built-in hub part": self.module("builtin", '[hub]\nentry = "hub/i.ts"\n'),
            "[[setup]] steps": self.plugin("withsetup", '[[setup]]\nid = "s"\nrun = "s.sh"\n'),
            "[host] units": self.plugin("withhost", '[host]\nunits = ["u.service"]\n'),
            "requires 'nothing-here'": self.plugin("needy", 'requires = ["nothing-here"]\n'),
            "needs core": self.plugin("future").parent / "future",
            "a name the server uses": self.plugin("backups"),
            "has a .env file": self.plugin("dotenv"),
            "already has a module called 'taken'": self.plugin("taken"),
        }
        self.write("modules/builtin/hub/i.ts", "export default {}\n")
        (cases["[[setup]] steps"] / "s.sh").write_text("true\n")
        text = (cases["needs core"] / "module.toml").read_text().replace('core = ">=0.1 <1.0"', 'core = ">=9.0"')
        (cases["needs core"] / "module.toml").write_text(text)
        (cases["has a .env file"] / ".env").write_text("X=1\n")
        self.plugin("taken", where=self.repo)
        for reason, folder in cases.items():
            with self.subTest(reason=reason), self.assertRaisesRegex(CornerError, reason.replace("[", "\\[")):
                self.run_install(folder)
        self.assertEqual(sorted(p.name for p in (self.root / "data" / "modules").iterdir()), [".staging"])

    def test_compose_problems_stop_the_install(self):
        def bad_loader(module, **kw):
            config = good_loader(module, **kw)
            config["services"][module.id]["privileged"] = True
            return config
        with self.assertRaisesRegex(CornerError, "'privileged' isn't allowed"):
            install(self.plugin(), self.site(), [self.repo], loader=bad_loader)
        self.assertFalse((self.root / "data" / "modules" / "weather").exists())

    def zip_of(self, entries, name="p.zip"):
        path = self.root / name
        with zipfile.ZipFile(path, "w") as zf:
            for arcname, data in entries:
                if isinstance(data, zipfile.ZipInfo):
                    zf.writestr(data, "/etc/passwd")
                else:
                    zf.writestr(arcname, data)
        return path

    def test_install_zip_with_top_folder(self):
        folder = self.plugin()
        entries = [(f"weather/{p.name}", p.read_text()) for p in folder.iterdir()]
        self.run_install(self.zip_of(entries + [("__MACOSX/._x", "junk")]))
        self.assertTrue((self.root / "data" / "modules" / "weather" / "compose.yml").is_file())

    def test_unsafe_zips(self):
        link = zipfile.ZipInfo("weather/link")
        link.external_attr = (0o120777 << 16)
        cases = {
            "'..' isn't allowed": [("../evil", "x")],
            "absolute paths": [("/etc/evil", "x")],
            "links aren't allowed": [("weather/module.toml", "id='weather'"), ("weather/link", link)],
        }
        for i, (reason, entries) in enumerate(cases.items()):
            with self.subTest(reason=reason), self.assertRaisesRegex(CornerError, reason):
                self.run_install(self.zip_of(entries, f"z{i}.zip"))
        self.assertFalse((self.root / "evil").exists())
        with self.assertRaisesRegex(CornerError, "not a readable zip"):
            self.run_install(self.write("junk.zip", "not a zip"))

    def test_size_limits(self):
        folder = self.plugin()
        with mock.patch.object(install_mod, "MAX_FILES", 1), self.assertRaisesRegex(CornerError, "more than 1 files"):
            self.run_install(folder)
        with mock.patch.object(install_mod, "MAX_BYTES", 10), self.assertRaisesRegex(CornerError, "MB unpacked"):
            extract_zip(self.zip_of([("weather/big", "x" * 100)]), self.root / "out")

    def test_folder_with_link_refused(self):
        folder = self.plugin()
        os.symlink("/etc/passwd", folder / "passwd")
        with self.assertRaisesRegex(CornerError, "links aren't allowed"):
            self.run_install(folder)

    def test_remove(self):
        self.run_install(self.plugin(), enable=True)
        with self.assertRaisesRegex(CornerError, "still has \\[modules.weather\\]"):
            remove("weather", self.site(), [self.repo])
        self.site_path.write_text(self.site_path.read_text().replace("[modules.weather]", ""))
        lines = remove("weather", self.site(), [self.repo])
        self.assertIn("removed weather", lines[0])
        self.assertTrue((self.root / "data" / "modules" / ".previous" / "weather").is_dir())
        self.plugin("taken", where=self.repo)
        with self.assertRaisesRegex(CornerError, "part of corner-server"):
            remove("taken", self.site(), [self.repo])
        with self.assertRaisesRegex(CornerError, "no installed module"):
            remove("../data", self.site(), [self.repo])

    def test_check_installed(self):
        self.run_install(self.plugin())
        lines = check_installed("weather", self.site(), [self.repo], loader=good_loader)
        self.assertIn("passes the plugin checks", lines[0])

    def test_cli_reports_install_problems(self):
        err = io.StringIO()
        with redirect_stderr(err), redirect_stdout(io.StringIO()):
            code = main(["module", "install", str(self.root / "missing"), "--site", str(self.site_path)])
        self.assertEqual(code, 1)
        self.assertIn("no such folder or zip", err.getvalue())
