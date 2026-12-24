"""Build throwaway module folders and sites in a temp dir for tests."""
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

from corner import nightly


class TempTree(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.mods = self.root / "modules"
        self.mods.mkdir()
        # corner up writes a systemd user timer: never into the account running the
        # tests (it did once, on a machine with lingering on). Lingering is off here
        # unless a test makes the file.
        self.linger, self.units = self.root / "linger", self.root / "units"
        self.linger.mkdir()
        for name, value in (("LINGER", self.linger), ("user_units", lambda: self.units)):
            patch = mock.patch.object(nightly, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(text).lstrip(), encoding="utf-8")
        return path

    def module(self, mid, extra="", compose=True, core=">=0.1 <1.0"):
        """A valid module; `extra` is appended TOML."""
        head = f'''
            id = "{mid}"
            name = "Module {mid}"
            version = "1.0.0"
            core = "{core}"
            summary = "Test module {mid}."
        '''
        body = textwrap.dedent(head).lstrip() + textwrap.dedent(extra)
        if compose:
            body += '\n[compose]\nfile = "compose.yml"\n'
            self.write(f"modules/{mid}/compose.yml",
                       f'services:\n  {mid}:\n    image: busybox\n    profiles: ["{mid}"]\n')
        folder = self.mods / mid
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "module.toml").write_text(body, encoding="utf-8")
        return folder

    def site(self, modules_toml="", name="Test", extra_site=""):
        return self.write("data/site.toml", f'''
            [site]
            name = "{name}"
            data_dir = "{self.root / 'data'}"
            module_paths = ["../modules"]
            {extra_site}
        ''' + textwrap.dedent(modules_toml))
