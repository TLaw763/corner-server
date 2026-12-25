"""The movies module as shipped (T-024): it scans clean and renders with the
core. Its steps run against real Radarr and Jellyfin in CI
(scripts/ci-core-up.sh); the shared step helpers are tested in test_series."""
import subprocess
import sys

from corner import REPO_ROOT
from corner.modules import scan
from corner.render import plan, render
from corner.site import load_site, read_env

from .helpers import TempTree

MODULES = REPO_ROOT / "modules"
PATHS = [REPO_ROOT / "core", MODULES]


class MoviesModuleTests(TempTree):
    def site(self, extra="", series=False):
        return load_site(self.write("data/site.toml", f'''
            [site]
            name = "T"
            data_dir = "{self.root / 'data'}"
            [core]
            media_dir = "{self.root / 'media'}"
            {"[modules.series]" if series else ""}
            [modules.movies]
            {extra}
        '''))

    def test_scans_clean(self):
        mods, broken = scan([MODULES])
        self.assertNotIn("movies", broken)
        movies = mods["movies"]
        self.assertEqual([s["id"] for s in movies.setup], ["sign-in", "radarr", "jellyfin"])
        self.assertFalse(any(s.get("root") or s.get("interactive") for s in movies.setup))
        for step in movies.setup:
            subprocess.run([sys.executable, "-m", "py_compile", str(movies.path / step["run"])], check=True)

    def test_renders_with_defaults_and_makes_the_key(self):
        site = self.site()
        ordered, values = plan(site, PATHS)
        self.assertEqual([m.id for m in ordered][-1], "movies")
        self.assertEqual((values["movies"]["port"], values["movies"]["quality"]), (7878, "1080p"))
        render(site, PATHS)
        corner_env = read_env(self.root / "data" / "corner.env")
        self.assertEqual(corner_env["CORNER_MOVIES__PORT"], "7878")
        self.assertIn("movies", corner_env["COMPOSE_PROFILES"].split(","))
        key = read_env(self.root / "data" / ".env")["CORNER_MOVIES__API_KEY"]
        self.assertRegex(key, r"^[0-9a-f]{32}$")
        self.assertNotIn(key, (self.root / "data" / "corner.env").read_text())

    def test_with_series_each_gets_its_own_key_and_port(self):
        site = self.site(series=True)
        render(site, PATHS)
        env = read_env(self.root / "data" / ".env")
        self.assertNotEqual(env["CORNER_SERIES__API_KEY"], env["CORNER_MOVIES__API_KEY"])
        corner_env = read_env(self.root / "data" / "corner.env")
        self.assertEqual((corner_env["CORNER_SERIES__PORT"], corner_env["CORNER_MOVIES__PORT"]), ("8989", "7878"))
        self.assertTrue({"series", "movies"} <= set(corner_env["COMPOSE_PROFILES"].split(",")))

    def test_quality_is_checked(self):
        with self.assertRaisesRegex(Exception, "must be one of 1080p, 720p"):
            plan(self.site('quality = "4k"'), PATHS)
