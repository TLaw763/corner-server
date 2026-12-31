"""The anime module as shipped (T-026): it scans clean, needs series, comes
before downloads, and its audio formats sort release names. The steps run
against real Sonarr, Jellyfin and Seerr in CI (scripts/ci-check-anime.py)."""
import re
import subprocess
import sys
import unittest

from corner import REPO_ROOT
from corner.modules import scan
from corner.render import plan, render
from corner.site import load_site, read_env

from .helpers import TempTree

MODULES = REPO_ROOT / "modules"
PATHS = [REPO_ROOT / "core", MODULES]
sys.path.insert(0, str(MODULES / "anime" / "setup"))
import animekit as ak  # noqa: E402

DUB, DUAL, FOREIGN = "Audio: English Dub", "Audio: Dual/Multi", "Audio: Foreign only"
SUBS = "Subs: Foreign only"
RELEASES = {
    "[SubsPlease] Overgeared - 09 (1080p) [A1B2C3D4].mkv": set(),
    "[Erai-raws] Overgeared - 09 [1080p CR WEB-DL AVC AAC][MultiSub][A1B2C3D4]": set(),
    "[ToonsHub] Overgeared S01E09 1080p CR WEB-DL AAC2.0 H.264 (Multi-Subs)": set(),
    "Overgeared.S01E09.1080p.WEB.H264-SKYANiME": set(),
    "[Yameii] Overgeared - S01E09 [English Dub] [CR WEB-DL 1080p H264 AAC] [A1B2C3D4]": {DUB},
    "Overgeared.S01E09.DUBBED.1080p.WEB.H264-SKYANiME": {DUB},
    "Overgeared S01E09 1080p EngDub x264": {DUB},
    "Overgeared.S01E09.1080p.CR.WEB-DL.DUAL.AAC2.0.H.264-VARYG": {DUAL},
    "[Judas] Overgeared - S01E09 [1080p][HEVC x265][Dual-Audio][Multi-Subs]": {DUAL},
    "Overgeared S01E09 Multi-Audio 1080p": {DUAL},
    "[Tsundere-Raws] Overgeared 09 VOSTFR (CR) [WEB 1080p x264 AAC]": {FOREIGN},
    "Overgeared.S01E09.MULTi.1080p.WEB.x264": {FOREIGN},
    "Overgeared S01E09 Hindi Dubbed 1080p": {FOREIGN},
    # T-063: seen on brook, 2026-12-31
    "[TnS] Sentouin Hakenshimasu 01-12 [SUB ITA][BD 1080p H.265 Main10 FLAC MKV]": {SUBS},
    "[Aegi Stranding] Kanata no Astra 01-12 [Sub Ita][BD](1080p)[AVC 10bit AAC]": {SUBS},
    "[WF] BLEACH: Sennen Kessen-hen - 48 [WEB-DL CR 1080p x264 AAC][PT-BR] (Kashin-tan)": {SUBS},
    "[KTXP][Sentouin Hakenshimasu][01 12][GB](1080p)": {SUBS},
    "[Fansub] Overgeared - 09 [Spanish Subs][1080p]": {SUBS},
    "Overgeared - 09 Legendado 1080p": {SUBS},
    "[Aegi] Overgeared - 09 [Sub Ita Eng][1080p]": set(),
    "[Group] Overgeared - 09 [Multiple Subtitles][PT-BR][1080p]": set(),
    "[Group] Overgeared - 09 [EngSubs][ITA Sub][1080p]": set(),
    "[VARYG] Black Clover S02E13 1080p CR WEB-DL (Multi-Subs) {Tags:L0;V9;C1;A=ja;S=en,ar,de,es419,frfr,it,ptbr;}": set(),
    "[Group] Overgeared - 09 [Sub ITA EN][1080p]": set(),
    "[Group] Overgeared - 09 [EN][PT-BR][1080p]": set(),
    "[Group] Overgeared - 09 [PT-BR] {Tags:A=ja;S=ar,en,ptbr;}": set(),
    "[Group] Overgeared - 09 [PT-BR] {Tags:A=ja;S=ar,es419,ptbr;}": {SUBS},
    "[Knight-Subs] Bleach Thousand-Year Blood War - E44v2 (1080p CR WEB-DL) [Eng-Subs]": set(),
    "[SubsPlease] Sentouin, Hakenshimasu! (01-12) (1080p) [Batch]": set(),
    "Overgeared S01E09 Subaru and the Italian Job 1080p WEB H264": set(),
}


def formats_of(title):
    return {name for name, rules in ak.FORMATS.items()
            if all(bool(re.search(pattern, title, re.I)) != negate for _, pattern, negate in rules)}


class AnimeModuleTests(TempTree):
    def site(self, modules):
        return load_site(self.write("data/site.toml", f'''
            [site]
            name = "T"
            data_dir = "{self.root / 'data'}"
            [core]
            media_dir = "{self.root / 'media'}"
            {modules}
        '''))

    def test_scans_clean(self):
        mods, broken = scan([MODULES])
        self.assertNotIn("anime", broken)
        for step in mods["anime"].setup:
            subprocess.run([sys.executable, "-m", "py_compile", str(mods["anime"].path / step["run"])], check=True)

    def test_needs_series(self):
        with self.assertRaisesRegex(Exception, "requires 'series'"):
            plan(self.site("[modules.anime]"), PATHS)

    def test_set_up_after_series_and_before_downloads(self):
        ordered, values = plan(self.site("[modules.downloads]\n[modules.anime]\n[modules.series]"), PATHS)
        ids = [m.id for m in ordered]
        self.assertLess(ids.index("series"), ids.index("anime"))
        self.assertLess(ids.index("anime"), ids.index("downloads"))
        self.assertEqual(values["anime"]["audio"], "any")

    def test_renders_without_a_compose_file(self):
        site = self.site("[modules.anime]\n[modules.series]")
        render(site, PATHS)
        env = read_env(self.root / "data" / "corner.env")
        self.assertIn("anime", env["COMPOSE_PROFILES"].split(","))
        self.assertEqual(env["CORNER_ANIME__AUDIO"], "any")


class AudioTests(unittest.TestCase):
    def test_release_names_sort_by_audio(self):
        for title, want in RELEASES.items():
            with self.subTest(title):
                self.assertEqual(formats_of(title), want)

    BASE = {"id": 4, "name": "HD-1080p", "upgradeAllowed": False,
            "formatItems": [{"name": "x264", "score": 100}] + [{"name": n, "score": 0} for n in ak.FORMATS]}

    def takes(self, audio, title):
        name, scores, minimum = ak.PROFILES[audio]
        profile = ak.new_profile(self.BASE, name, scores, minimum)
        score = {i["name"]: i["score"] for i in profile["formatItems"]}
        return sum(score[f] for f in formats_of(title)) >= profile["minFormatScore"]

    def test_each_profile_takes_only_its_audio(self):
        for audio, wanted in (("dub", {DUB}), ("dual", {DUAL}), ("japanese", set())):
            for title, formats in RELEASES.items():
                with self.subTest(audio=audio, title=title):
                    self.assertEqual(self.takes(audio, title), formats == wanted)

    def test_new_profile_is_a_copy_and_keeps_x264(self):
        profile = ak.new_profile(self.BASE, "P", {DUB: 1000}, 1000)
        self.assertNotIn("id", profile)
        self.assertEqual((profile["cutoffFormatScore"], profile["upgradeAllowed"]), (1100, True))
        self.assertEqual(profile["formatItems"][0]["score"], 100)
        self.assertEqual(self.BASE["formatItems"][1]["score"], 0)

    def test_an_older_install_gets_the_new_format_scored(self):
        """Sonarr adds a new format to every profile at 0; rescore fills it in (T-063)."""
        for _, scores, _ in ak.PROFILES.values():
            old = {"formatItems": [{"name": n, "score": s} for n, s in scores.items() if n != SUBS]
                   + [{"name": SUBS, "score": 0}]}
            self.assertTrue(ak.rescore(old, scores))
            self.assertEqual(old["formatItems"][-1]["score"], ak.BLOCK)

    def test_rescore_keeps_what_the_owner_tuned(self):
        profile = {"formatItems": [{"name": DUB, "score": 0}, {"name": DUAL, "score": 50}]}
        self.assertTrue(ak.rescore(profile, {DUB: 1000, DUAL: ak.BLOCK}))
        self.assertEqual([i["score"] for i in profile["formatItems"]], [1000, 50])
        self.assertFalse(ak.rescore(profile, {DUB: 1000, DUAL: ak.BLOCK}))


if __name__ == "__main__":
    unittest.main()
