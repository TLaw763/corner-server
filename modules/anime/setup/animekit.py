"""What Sonarr needs for anime (T-026): audio formats and profiles. Pure, so
cli/tests/test_anime.py checks them against real release names."""
import copy

TAG = "anime"
ROOT = "/data/media/anime"   # <media_dir>/anime, the same path Jellyfin sees
QUALITY = {"1080p": "HD-1080p", "720p": "HD-720p"}
BLOCK = -10000

# Release names only: one that names no dub or dual audio counts as Japanese.
# Sonarr matches without looking at case.
LANGUAGES = "hindi|tamil|telugu|korean|chinese|mandarin|german|french|italian|spanish|latino|portuguese|russian|arabic|thai|indonesian"
# How release names shorten those languages next to "sub" ("SUB ITA").
CODES = "ita|fr|fre|fra|ger|deu|esp|spa|lat|por|pt|rus|ara|pol|tur|vie|indo|kor|chi|chs|cht|hin"
# format -> [(what, pattern, negated)]; every condition must hold.
FORMATS = {
    # "English Dub", "Dubbed", "EngDub"; not "Hindi Dub".
    "Audio: English Dub": [
        ("dub", r"\b(?:en(?:g(?:lish)?)?[ ._-]?)?dub(?:bed)?\b", False),
        ("not another language's", rf"\b(?:{LANGUAGES})[ ._-]?dub(?:bed)?\b", True),
    ],
    # "Dual Audio", "Multi-Audio", scene "DUAL"; not "Multi-Subs".
    "Audio: Dual/Multi": [("dual or multi audio", r"\b(?:dual|multi)[ ._-]?audio\b|\bdual\b", False)],
    # French releases (scene MULTi too) and dubs in other languages.
    "Audio: Foreign only": [(
        "French or another dub",
        r"\b(?:vostfr|vff?|truefrench|tsundere[ ._-]?raws)\b|\bmulti\b(?![ ._-]*(?:sub|audio))"
        rf"|\b(?:{LANGUAGES})[ ._-]?(?:dub(?:bed)?|audio)\b", False)],
    # "SUB ITA", "[PT-BR]", "Legendado", "[CHS]", and no sign of English subs too
    # (T-063). A name without any label still passes: only the file itself could tell.
    "Subs: Foreign only": [
        ("another language's subs",
         rf"\bsub(?:s|bed|titles?|titulado)?[ ._-]*(?:{LANGUAGES}|{CODES})\b"
         rf"|\b(?:{LANGUAGES}|{CODES})[ ._-]?sub(?:s|bed|titles?)?\b"
         r"|\bpt[ ._-]?br\b|\bvostit\b|\blegendado\b|\bnapisy\b"
         r"|\[(?:gb|big5|chs|cht)(?:[ ._&-]?jpn?)?\]|字幕|简体|繁體|简繁", False),
        ("no English or multiple subs",
         r"\beng(?:lish)?(?![a-z])|\beng(?:lish)?[ ._-]?sub|\be[ ._-]?subs?\b"
         r"|\bmulti(?:ple)?[ ._-]*sub"
         r"|\bS=(?:[a-z0-9-]+,)*en\b|\[en\]|\bsub(?:s|bed|titles?)?\b[^\])]*\ben\b", True),
    ],
}
DUB, DUAL, FOREIGN, FOREIGN_SUBS = FORMATS
# setting -> (profile, format scores, minimum score). x264 keeps its +100 from
# the series module, so it only decides between releases with the right audio.
PROFILES = {
    "dub": ("Anime - English Dub", {DUB: 1000, DUAL: BLOCK, FOREIGN: BLOCK, FOREIGN_SUBS: BLOCK}, 1000),
    "japanese": ("Anime - Japanese", {DUB: BLOCK, DUAL: BLOCK, FOREIGN: BLOCK, FOREIGN_SUBS: BLOCK}, 0),
    "dual": ("Anime - Dual Audio", {DUAL: 1000, DUB: BLOCK, FOREIGN: BLOCK, FOREIGN_SUBS: BLOCK}, 1000),
}


def custom_format(name):
    return {
        "name": name,
        "includeCustomFormatWhenRenaming": False,
        "specifications": [{
            "name": what,
            "implementation": "ReleaseTitleSpecification",
            "negate": negate,
            "required": True,
            "fields": [{"name": "value", "value": pattern}],
        } for what, pattern, negate in FORMATS[name]],
    }


def new_profile(base, name, scores, minimum):
    """A copy of the series profile that only takes the wanted audio."""
    profile = copy.deepcopy(base)
    profile.pop("id", None)
    profile.update(name=name, upgradeAllowed=True, minFormatScore=minimum, cutoffFormatScore=minimum + 100)
    for item in profile["formatItems"]:
        item["score"] = scores.get(item["name"], item["score"])
    return profile


def rescore(profile, scores):
    """Put corner's scores back where Sonarr has 0 (a format deleted and made
    again); scores the owner tuned are kept. True if anything changed."""
    changed = False
    for item in profile["formatItems"]:
        if item["score"] == 0 and scores.get(item["name"]):
            item["score"] = scores[item["name"]]
            changed = True
    return changed
