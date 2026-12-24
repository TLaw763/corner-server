"""Core services (T-020): [core] in site.toml, always on, rendered files, and
corner up/down/status with a fake Docker."""
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from corner import REPO_ROOT, up as up_mod
from corner.doctor import GB
from corner.errors import CornerError
from corner.render import local_timezone, plan, render
from corner.site import load_site

from .helpers import TempTree

CORE = REPO_ROOT / "core"


class CoreSiteTests(TempTree):
    def paths(self):
        return [CORE, self.mods]

    def test_core_is_always_on_first_with_defaults(self):
        self.module("web")
        ordered, values = plan(load_site(self.site("[modules.web]\n")), self.paths())
        self.assertEqual([m.id for m in ordered], ["core", "web"])
        self.assertEqual(values["core"]["hub_port"], 80)
        self.assertEqual(values["core"]["hub_tag"], "")

    def test_core_table_answers_its_settings(self):
        site = load_site(self.write("data/site.toml", f'''
            [site]
            name = "T"
            data_dir = "{self.root / 'data'}"
            [core]
            hub_port = 8080
            media_dir = "/mnt/media"
        '''))
        _, values = plan(site, self.paths())
        self.assertEqual((values["core"]["hub_port"], values["core"]["media_dir"]), (8080, "/mnt/media"))

    def test_bad_core_values_and_typos_are_refused(self):
        site = load_site(self.write("data/site.toml", f'''
            [site]
            name = "T"
            data_dir = "{self.root / 'data'}"
            [core]
            hub_port = 70000
            media_dir = "relative"
            hub_prot = 1
        '''))
        with self.assertRaises(CornerError) as ctx:
            plan(site, self.paths())
        text = "\n".join(ctx.exception.problems)
        self.assertIn("[core]", text)
        for word in ("hub_port", "media_dir", "hub_prot"):
            self.assertIn(word, text)

    def test_modules_core_table_is_refused(self):
        with self.assertRaises(CornerError) as ctx:
            load_site(self.site("[modules.core]\n"))
        self.assertIn("[core] table", ctx.exception.problems[0])

    def test_broken_core_stops_render_instead_of_dropping_it(self):
        broken = self.root / "core"
        broken.mkdir()
        (broken / "module.toml").write_text((CORE / "module.toml").read_text().replace('kind = "core"', 'kind = "nope"'))
        (broken / "compose.yml").write_text((CORE / "compose.yml").read_text())
        with self.assertRaises(CornerError) as ctx:
            plan(load_site(self.site("")), [broken, self.mods])
        self.assertIn("core services can't load", ctx.exception.problems[0])
        self.assertIn("kind", "\n".join(ctx.exception.problems))

    def test_core_settings_without_core_module(self):
        site = load_site(self.write("data/site.toml", f'''
            [site]
            name = "T"
            data_dir = "{self.root / 'data'}"
            [core]
            hub_port = 81
        '''))
        with self.assertRaises(CornerError) as ctx:
            plan(site, [self.mods])
        self.assertIn("no core services", ctx.exception.problems[0])

    def test_module_port_clashing_with_the_hub(self):
        self.module("web", extra='''
            [[settings]]
            key = "port"
            type = "port"
            label = "Port"
            default = 80
        ''', compose=False)
        mt = self.mods / "web" / "module.toml"
        mt.write_text(mt.read_text().replace('summary = "Test module web."', 'summary = "Test module web."\n[compose]\nfile = "compose.yml"\nports = ["{port}"]'))
        self.write("modules/web/compose.yml", 'services:\n  web:\n    image: busybox\n    profiles: ["web"]\n')
        with self.assertRaises(CornerError) as ctx:
            plan(load_site(self.site("[modules.web]\n")), self.paths())
        self.assertIn("port 80 is already used by 'core'", "\n".join(ctx.exception.problems))

    def test_render_layout_hub_folder_homepage_and_no_stale_hub_json(self):
        self.module("web")
        out = self.root / "data"
        out.mkdir(exist_ok=True)
        (out / "hub.json").write_text("{}")   # where it lived before T-017
        site = load_site(self.site("[modules.web]\n", name="Brook"))
        written = render(site, self.paths())
        self.assertEqual(sorted(written), ["compose.generated.yml", "corner.env", "homepage/services.yaml",
                                           "homepage/settings.yaml", "hub/hub.json"])
        self.assertFalse((out / "hub.json").exists())
        self.assertEqual(sorted(p.name for p in (out / "hub").iterdir()), ["hub.json"])
        env = (out / "corner.env").read_text()
        for line in (f"CORNER_RENDERED='{out}'", f"CORNER_UID={os.getuid()}", f"CORNER_GID={os.getgid()}",
                     "CORNER_HOSTNAME=", "CORNER_TZ=", "CORNER_CORE__HUB_PORT='80'"):
            self.assertIn(line, env)
        settings = json.loads((out / "homepage" / "settings.yaml").read_text().split("\n", 1)[1])
        self.assertEqual(settings["title"], "Brook")
        compose = (out / "compose.generated.yml").read_text()
        self.assertIn(json.dumps(str(CORE / "compose.yml")), compose)


class TimezoneTests(unittest.TestCase):
    def test_reads_etc_timezone_then_localtime_link(self):
        with tempfile.TemporaryDirectory() as tmp:
            etc = Path(tmp)
            self.assertEqual(local_timezone(etc), "Etc/UTC")
            os.symlink("/usr/share/zoneinfo/Africa/Johannesburg", etc / "localtime")
            self.assertEqual(local_timezone(etc), "Africa/Johannesburg")
            (etc / "timezone").write_text("Europe/Lisbon\n")
            self.assertEqual(local_timezone(etc), "Europe/Lisbon")


def fake_usage(free_gb):
    return lambda path: shutil._ntuple_diskusage(1000 * GB, 1000 * GB - free_gb * GB, free_gb * GB)


def ps_row(service, state="running", health="", ports=()):
    return {"Service": service, "State": state, "Health": health,
            "Publishers": [{"PublishedPort": p, "TargetPort": 1} for p in ports]}


class FakeDocker:
    """Answers the compose commands corner up/down/status run."""
    def __init__(self, config, ps_sequence, up_code=0):
        self.config = config
        self.ps_sequence = list(ps_sequence)
        self.up_code = up_code
        self.calls = []

    def __call__(self, cmd, capture=True):
        self.calls.append(cmd)
        args = cmd[cmd.index("compose") + 5:]
        if args[:1] == ["config"]:
            return 0, json.dumps(self.config)
        if args[:1] == ["ps"]:
            rows = self.ps_sequence.pop(0) if len(self.ps_sequence) > 1 else self.ps_sequence[0]
            return 0, "\n".join(json.dumps(r) for r in rows)
        if args[:1] == ["up"]:
            return self.up_code, ""
        if args[:1] == ["down"]:
            return 0, ""
        raise AssertionError(cmd)


class UpBase(TempTree):
    def setUp(self):
        super().setUp()
        self.media = self.root / "media"
        self.media.mkdir()
        self.data = self.root / "data"
        self.site_path = self.write("data/site.toml", f'''
            [site]
            name = "T"
            data_dir = "{self.data}"
            [core]
            media_dir = "{self.media}"
        ''')
        self.site = load_site(self.site_path)
        self.config = {"services": {
            "hub": {"ports": [{"published": "80", "target": 3080}],
                    "volumes": [{"type": "bind", "source": str(self.data / "hub"), "target": "/data"}]},
            "jellyfin": {"ports": [{"published": "8096", "target": 8096}],
                         "volumes": [{"type": "bind", "source": str(self.data / "apps" / "jellyfin"), "target": "/config"},
                                     {"type": "bind", "source": str(self.media), "target": "/data/media"}]},
        }}
        self.said = []

    def up(self, docker, probe=lambda port: False, free_gb=400, **kw):
        clock = iter(range(0, 10_000, 3))
        return up_mod.up(self.site, [CORE], runner=docker, probe=probe, say=self.said.append,
                         sleep=lambda s: None, clock=lambda: next(clock), usage=fake_usage(free_gb), **kw)



class UpTests(UpBase):
    def test_up_renders_makes_folders_starts_and_waits_for_health(self):
        docker = FakeDocker(self.config, [
            [],                                                        # before up: nothing runs
            [ps_row("hub", health="starting"), ps_row("jellyfin", health="starting")],
            [ps_row("hub", health="healthy", ports=[80]), ps_row("jellyfin", health="healthy", ports=[8096])],
        ])
        self.up(docker)
        self.assertTrue((self.data / "apps" / "jellyfin").is_dir())
        self.assertTrue((self.data / "hub" / "hub.json").is_file())
        up_call = next(c for c in docker.calls if "up" in c)
        self.assertEqual(up_call[:6], ["docker", "compose", "--env-file", str(self.data / "corner.env"),
                                       "-f", str(self.data / "compose.generated.yml")])
        self.assertEqual(up_call[6:], ["up", "-d", "--remove-orphans"])
        self.assertTrue(any(line.startswith("hub ") and line.rstrip().endswith("80") for line in self.said))
        self.assertTrue(any("http://" in line and ".local/" in line for line in self.said))

    def test_up_sets_up_kuma_after_health_only_when_kuma_runs(self):
        calls = []
        def node(stack, text):
            calls.append(text)
            return {"ok": True, "needSetup": False, "loginOk": True}
        self.up(FakeDocker(self.config, [[], [ps_row("hub"), ps_row("jellyfin")]]), kuma_node=node)
        self.assertEqual(calls, [])   # no uptime-kuma service here
        self.config["services"]["uptime-kuma"] = {"ports": [{"published": "3001", "target": 3001}]}
        self.up(FakeDocker(self.config, [[], [ps_row("hub"), ps_row("jellyfin"), ps_row("uptime-kuma")]]), kuma_node=node)
        self.assertEqual(len(calls), 1)   # asked whether Kuma needs setup
        self.assertTrue(any("corner logins set kuma" in line for line in self.said))  # account exists, login unknown

    def test_setup_steps_run_after_health_and_a_failure_is_an_error(self):
        from corner.setup import StepResult
        seen = []
        def steps(site, ordered, say, before_start=False):
            seen.append(([m.id for m in ordered], before_start))
            if before_start:
                return [StepResult("x", "early", "done", "ok")]
            return [StepResult("x", "first", "done", "ok"), StepResult("x", "second", "failed", "boom")]
        with self.assertRaises(CornerError) as cm:
            self.up(FakeDocker(self.config, [[], [ps_row("hub"), ps_row("jellyfin")]]), run_steps=steps)
        self.assertEqual(seen, [(["core"], True), (["core"], False)])   # before start, then after health
        text = "\n".join(cm.exception.problems)
        self.assertIn("the services are up", text)
        self.assertIn("x/second: boom", text)
        self.assertNotIn("x/first", text)

    def test_skipped_setup_steps_are_not_an_error(self):
        from corner.setup import StepResult
        rows = self.up(FakeDocker(self.config, [[], [ps_row("hub"), ps_row("jellyfin")]]),
                       run_steps=lambda site, ordered, say, before_start=False: [StepResult("x", "one", "skipped", "needs a key")])
        self.assertTrue(rows)

    def test_a_failed_before_start_step_starts_nothing(self):
        from corner.setup import StepResult
        docker = FakeDocker(self.config, [[], [ps_row("hub"), ps_row("jellyfin")]])
        def steps(site, ordered, say, before_start=False):
            return [StepResult("x", "early", "failed", "can't write the config")] if before_start else []
        with self.assertRaises(CornerError) as cm:
            self.up(docker, run_steps=steps)
        self.assertIn("nothing was started", cm.exception.problems[0])
        self.assertIn("x/early: can't write the config", cm.exception.problems[1])
        self.assertFalse([c for c in docker.calls if "up" in c[6:7]])   # no `docker compose up`

    def test_a_skipped_before_start_step_holds_its_modules_later_steps(self):
        from corner.setup import StepResult
        later = []
        def steps(site, ordered, say, before_start=False):
            if before_start:
                return [StepResult("core", "early", "skipped", "not yet")]
            later.append([m.id for m in ordered])
            return []
        self.up(FakeDocker(self.config, [[], [ps_row("hub"), ps_row("jellyfin")]]), run_steps=steps)
        self.assertEqual(later, [[]])   # core's later steps didn't run
        self.assertTrue(any("its other steps wait" in line for line in self.said))

    def test_pull_flag(self):
        docker = FakeDocker(self.config, [[], [ps_row("hub"), ps_row("jellyfin")]])
        self.up(docker, pull=True)
        self.assertIn(["up", "-d", "--remove-orphans", "--pull", "always"],
                      [c[6:] for c in docker.calls])

    def test_missing_media_folder_is_an_error_not_created(self):
        self.media.rmdir()
        with self.assertRaises(CornerError) as ctx:
            self.up(FakeDocker(self.config, [[]]))
        self.assertIn("media_dir", ctx.exception.problems[0])
        self.assertFalse(self.media.exists())

    def test_port_held_by_another_program(self):
        docker = FakeDocker(self.config, [[]])
        with self.assertRaises(CornerError) as ctx:
            self.up(docker, probe=lambda port: port == 80)
        self.assertIn("port 80 (for 'hub') is already in use", ctx.exception.problems[0])
        self.assertFalse(any("up" in c for c in docker.calls))

    def test_port_held_by_our_own_running_hub_is_fine(self):
        running = [ps_row("hub", health="healthy", ports=[80]), ps_row("jellyfin", health="healthy", ports=[8096])]
        self.up(FakeDocker(self.config, [running, running]), probe=lambda port: True)

    def test_unhealthy_service_stops_with_its_name(self):
        docker = FakeDocker(self.config, [[], [ps_row("hub", health="healthy"), ps_row("jellyfin", health="unhealthy")]])
        with self.assertRaises(CornerError) as ctx:
            self.up(docker)
        self.assertIn("'jellyfin' is unhealthy", ctx.exception.problems[0])

    def test_timeout_names_the_slow_service(self):
        docker = FakeDocker(self.config, [[], [ps_row("hub", health="healthy"), ps_row("jellyfin", health="starting")]])
        with self.assertRaises(CornerError) as ctx:
            self.up(docker, timeout=10)
        self.assertIn("'jellyfin' is still starting after 10 s", ctx.exception.problems[0])

    def test_compose_up_failing(self):
        with self.assertRaises(CornerError) as ctx:
            self.up(FakeDocker(self.config, [[]], up_code=1))
        self.assertIn("docker compose up failed", ctx.exception.problems[0])

    def test_down_and_status(self):
        with self.assertRaises(CornerError):
            up_mod.down(self.site, runner=FakeDocker(self.config, [[]]), say=self.said.append)
        render(self.site, [CORE])
        docker = FakeDocker(self.config, [[ps_row("hub", health="healthy", ports=[80]), ps_row("jellyfin", state="exited")]])
        self.assertFalse(up_mod.status(self.site, runner=docker, say=self.said.append))
        self.assertTrue(any("exited" in line for line in self.said))
        up_mod.down(self.site, runner=docker, say=self.said.append)
        self.assertEqual(docker.calls[-1][6:], ["down", "--remove-orphans"])

    def test_app_folders_made_through_a_symlinked_data_dir(self):
        real = self.root / "real-data"
        real.mkdir()
        link = self.root / "linked"
        link.symlink_to(real)
        made = up_mod.prepare_folders([link / "apps" / "jellyfin", self.media], [link])
        self.assertEqual(made, [link / "apps" / "jellyfin"])
        self.assertTrue((real / "apps" / "jellyfin").is_dir())


class ParseTests(unittest.TestCase):
    def test_ps_formats(self):
        self.assertEqual(up_mod.parse_ps(""), [])
        self.assertEqual(up_mod.parse_ps('[{"Service": "a"}]'), [{"Service": "a"}])
        self.assertEqual(up_mod.parse_ps('{"Service": "a"}\n{"Service": "b"}\n'), [{"Service": "a"}, {"Service": "b"}])

    def test_states(self):
        self.assertEqual(up_mod.service_state(ps_row("a")), "running")
        self.assertEqual(up_mod.service_state(ps_row("a", health="healthy")), "healthy")
        self.assertEqual(up_mod.service_state(ps_row("a", state="exited", health="healthy")), "exited")

    def test_addresses_skip_port_80(self):
        config = {"services": {"hub": {"ports": [{"published": "80"}]}, "jellyfin": {"ports": [{"published": "8096"}]}}}
        self.assertEqual(up_mod.addresses(config, "brook"),
                         [("hub", "http://brook.local/"), ("Jellyfin", "http://brook.local:8096/")])


class StorageContractTests(TempTree):
    def test_media_folders_are_checked(self):
        from corner.modules import load_module
        ok = self.module("good", extra='\n[storage]\nmedia = ["tv", "downloads/tv"]\n')
        self.assertEqual(load_module(ok).media, ["tv", "downloads/tv"])
        for bad in ('"/abs"', '"../up"', '"a/../b"', '"./x"', '"a//b"', '" tv"', '"tv/"', '3'):
            folder = self.module("bad", extra=f'\n[storage]\nmedia = [{bad}]\n')
            with self.assertRaises(CornerError, msg=bad):
                load_module(folder)

    def test_unknown_storage_key(self):
        from corner.modules import load_module
        with self.assertRaises(CornerError) as ctx:
            load_module(self.module("x", extra='\n[storage]\nmdia = ["tv"]\n'))
        self.assertIn("unknown key 'mdia' in [storage]", ctx.exception.problems[0])


class StorageUpTests(UpBase):
    def test_up_makes_media_folders_of_enabled_modules(self):
        self.module("series", extra='\n[storage]\nmedia = ["tv", "downloads/tv"]\n')
        self.module("off", extra='\n[storage]\nmedia = ["never"]\n')
        self.site_path.write_text(self.site_path.read_text().replace(
            "[core]", 'module_paths = ["../modules"]\n[core]', 1) + "\n[modules.series]\n[modules.off]\nenabled = false\n")
        self.site = load_site(self.site_path)
        clock = iter(range(0, 10_000, 3))
        up_mod.up(self.site, [CORE, self.mods], runner=FakeDocker(self.config, [[], [ps_row("hub"), ps_row("jellyfin")]]),
                  probe=lambda p: False, say=self.said.append, sleep=lambda s: None,
                  clock=lambda: next(clock), usage=fake_usage(400))
        self.assertTrue((self.media / "tv").is_dir())
        self.assertTrue((self.media / "downloads" / "tv").is_dir())
        self.assertFalse((self.media / "never").exists())

    def test_up_refuses_below_min_free_and_warns_below_warn(self):
        with self.assertRaises(CornerError) as ctx:
            self.up(FakeDocker(self.config, [[]]), free_gb=5)
        self.assertIn("only 5 GB free", ctx.exception.problems[0])
        self.assertIn("min_free_gb", ctx.exception.problems[0])
        self.up(FakeDocker(self.config, [[], [ps_row("hub"), ps_row("jellyfin")]]), free_gb=30)
        self.assertTrue(any(line.startswith("warn:") and "30 GB free" in line for line in self.said))

    def test_limits_are_core_settings(self):
        self.site_path.write_text(self.site_path.read_text() + "min_free_gb = 1\nwarn_free_gb = 2\n")
        self.site = load_site(self.site_path)
        self.up(FakeDocker(self.config, [[], [ps_row("hub"), ps_row("jellyfin")]]), free_gb=3)
        self.assertFalse(any(line.startswith("warn:") and "free" in line for line in self.said))


class DoctorTests(UpBase):
    def doctor(self, docker_ok=True, free_gb=400, probe=lambda p: False):
        def runner(cmd, capture=True):
            if cmd[:2] == ["docker", "info"]:
                return (0, "29.1.0\n") if docker_ok else (1, "")
            return 0, ""
        return up_mod.doctor(self.site, [CORE], runner=runner, probe=probe, say=self.said.append,
                             usage=fake_usage(free_gb))

    def test_all_good(self):
        # A fresh install: only the backup lines (T-042) are warnings.
        self.assertEqual(self.doctor(), "warn")
        warned = [line for line in self.said if line.startswith("warn:")]
        self.assertEqual(len(warned), 2, warned)
        self.assertTrue(all("backup" in line for line in warned), warned)
        self.assertTrue(any("Docker 29.1.0" in line for line in self.said))

    def test_no_registry_login_needed(self):
        self.assertNotEqual(self.doctor(), "fail")
        self.assertFalse(any("ghcr.io" in line for line in self.said))

    def test_failures(self):
        self.assertEqual(self.doctor(docker_ok=False), "fail")
        self.said.clear()
        self.assertEqual(self.doctor(free_gb=2), "fail")
        self.said.clear()
        self.assertEqual(self.doctor(probe=lambda p: p == 8096), "fail")
        self.assertTrue(any("port 8096 (for 'core') is in use" in line for line in self.said))

    def test_missing_media_folder_fails(self):
        self.media.rmdir()
        self.assertEqual(self.doctor(), "fail")
        self.assertTrue(any("media folder" in line and "doesn't exist" in line for line in self.said))
        self.assertFalse(self.media.exists())   # doctor changes nothing

    def test_doctor_writes_nothing(self):
        self.doctor()
        self.assertFalse((self.data / "corner.env").exists())


class DoctorRobustnessTests(DoctorTests):
    """Code review of PR #9: doctor must print every check even when Docker is
    missing or down, and a file where a media folder belongs must not crash up."""

    def test_docker_missing_or_no_permission_is_a_fail_line_not_a_crash(self):

        def runner(cmd, capture=True):
            raise CornerError("Docker said 'permission denied': add this user to the docker group")
        result = up_mod.doctor(self.site, [CORE], runner=runner, probe=lambda p: True, say=self.said.append,
                               usage=fake_usage(400))
        self.assertEqual(result, "fail")
        text = "\n".join(self.said)
        self.assertIn("FAIL: Docker said 'permission denied'", text)
        self.assertIn("free on the disk", text)                         # storage still checked
        self.assertIn("ports and plugins not checked", text)
        self.assertNotIn("in use by another program", text)            # no blame without Docker

    def test_installed_plugin_with_docker_down_still_reports(self):
        plugin = self.data / "modules" / "plug"
        plugin.mkdir(parents=True)
        (plugin / "module.toml").write_text(
            'id = "plug"\nname = "P"\nversion = "1.0.0"\ncore = ">=0.1 <1.0"\nsummary = "p"\n'
            '[compose]\nfile = "compose.yml"\n')
        (plugin / "compose.yml").write_text('services:\n  plug:\n    image: x\n    profiles: ["plug"]\n')
        self.site_path.write_text(self.site_path.read_text() + "\n[modules.plug]\n")
        self.site = load_site(self.site_path)
        paths = [CORE, self.data / "modules"]
        result = up_mod.doctor(self.site, paths, runner=lambda cmd, capture=True: (1, ""),
                               probe=lambda p: False, say=self.said.append, usage=fake_usage(400))
        self.assertEqual(result, "fail")
        self.assertIn("can't reach Docker", "\n".join(self.said))

    def test_file_where_a_media_folder_belongs(self):
        self.module("series", extra='\n[storage]\nmedia = ["tv", "downloads/tv"]\n')
        self.site_path.write_text(self.site_path.read_text().replace(
            "[core]", 'module_paths = ["../modules"]\n[core]', 1) + "\n[modules.series]\n")
        self.site = load_site(self.site_path)
        (self.media / "tv").write_text("copied in by mistake")
        (self.media / "downloads").symlink_to(self.root / "nowhere")
        clock = iter(range(0, 10_000, 3))
        with self.assertRaises(CornerError) as ctx:
            up_mod.up(self.site, [CORE, self.mods], runner=FakeDocker(self.config, [[]]), probe=lambda p: False,
                      say=self.said.append, sleep=lambda s: None, clock=lambda: next(clock), usage=fake_usage(400))
        self.assertEqual(len(ctx.exception.problems), 2)
        self.assertTrue(all("move it away" in p for p in ctx.exception.problems))
        self.said.clear()
        self.assertEqual(up_mod.doctor(self.site, [CORE, self.mods], runner=lambda c, capture=True: (0, "29\n"),
                                       probe=lambda p: False, say=self.said.append, usage=fake_usage(400)), "fail")
        self.assertEqual(sum("move it away" in line for line in self.said), 2)

    def test_up_does_not_warn_about_folders_it_is_about_to_make(self):
        self.module("series", extra='\n[storage]\nmedia = ["tv"]\n')
        self.site_path.write_text(self.site_path.read_text().replace(
            "[core]", 'module_paths = ["../modules"]\n[core]', 1) + "\n[modules.series]\n")
        self.site = load_site(self.site_path)
        clock = iter(range(0, 10_000, 3))
        up_mod.up(self.site, [CORE, self.mods], runner=FakeDocker(self.config, [[], [ps_row("hub"), ps_row("jellyfin")]]),
                  probe=lambda p: False, say=self.said.append, sleep=lambda s: None, clock=lambda: next(clock),
                  usage=fake_usage(400))
        self.assertFalse(any("not made yet" in line for line in self.said))
