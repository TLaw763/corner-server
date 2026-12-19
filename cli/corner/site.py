"""Read an install's site.toml and its .env (ADR-0002, ADR-0003 §2).

site.toml layout:

    [site]
    name = "brook"                 # shown in the hub; also the default compose project
    data_dir = "/srv/corner"       # optional; default: the folder site.toml is in
    compose_project = "corner"     # optional; Clarence keeps "entertainment"
    module_paths = ["../modules"]  # optional, relative to site.toml; for examples and tests

    [core]                         # settings of the core services (always on, T-020)
    hub_port = 80

    [modules.tv-samsung]           # a table turns the module on
    tv.host = "192.168.1.20"       # answers to the module's [[settings]]

    [modules.games-ps3]
    enabled = false                # keeps the answers but turns the module off
"""
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .errors import CornerError, Problems
from .modules import MODULE_ID

_SITE_KEYS = {"name", "data_dir", "compose_project", "module_paths"}
_PROJECT = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
_ENV_LINE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$")


@dataclass
class Site:
    path: Path
    name: str
    data_dir: Path
    compose_project: str
    module_paths: list = field(default_factory=list)
    enabled: list = field(default_factory=list)     # module ids, in file order
    answers: dict = field(default_factory=dict)     # id -> raw table (minus 'enabled')
    core: dict = field(default_factory=dict)        # the [core] table: core services' settings


def load_site(path) -> Site:
    path = Path(path).resolve()
    where = str(path)
    try:
        with path.open("rb") as fh:
            data = tomllib.load(fh)
    except FileNotFoundError:
        raise CornerError(f"{where}: missing (create it, or pass --site)")
    except tomllib.TOMLDecodeError as exc:
        raise CornerError(f"{where}: not valid TOML ({exc})")

    p = Problems()
    for key in sorted(set(data) - {"site", "core", "modules"}):
        p.add(where, f"unknown table or key '{key}' (expected [site], [core] and [modules.<id>])")
    core = data.get("core", {})
    if not isinstance(core, dict):
        p.add(where, "[core] must be a table of the core services' settings")
        core = {}
    site = data.get("site")
    if not isinstance(site, dict):
        p.add(where, "a [site] table is required")
        site = {}
    for key in sorted(set(site) - _SITE_KEYS):
        p.add(where, f"unknown key '{key}' in [site]")
    name = site.get("name")
    if not isinstance(name, str) or not name.strip():
        p.add(where, "[site] 'name' is required")
    elif "\n" in name or "\r" in name:
        p.add(where, "[site] 'name' must be one line")
    data_dir = site.get("data_dir", str(path.parent))
    if not isinstance(data_dir, str) or not data_dir.startswith("/") or "\n" in data_dir or "\r" in data_dir:
        p.add(where, "[site] 'data_dir' must be a full path starting with /, on one line")
        data_dir = str(path.parent)
    project = site.get("compose_project", "corner")
    if not isinstance(project, str) or not _PROJECT.match(project):
        p.add(where, "[site] 'compose_project' must be lowercase letters, digits, - or _")
    paths = site.get("module_paths", [])
    if not isinstance(paths, list) or not all(isinstance(x, str) for x in paths):
        p.add(where, "[site] 'module_paths' must be a list of folders")
        paths = []

    modules = data.get("modules", {})
    if not isinstance(modules, dict):
        p.add(where, "'modules' must be [modules.<id>] tables")
        modules = {}
    enabled, answers = [], {}
    for mid, table in modules.items():
        if not MODULE_ID.match(mid):
            p.add(where, f"[modules.{mid}]: not a valid module id")
            continue
        if mid == "core":
            p.add(where, "[modules.core]: the core is always on; put its settings in a [core] table")
            continue
        if not isinstance(table, dict):
            p.add(where, f"[modules.{mid}] must be a table")
            continue
        table = dict(table)
        on = table.pop("enabled", True)
        if not isinstance(on, bool):
            p.add(where, f"[modules.{mid}] 'enabled' must be true or false")
            continue
        answers[mid] = table
        if on:
            enabled.append(mid)
    p.raise_if_any()
    return Site(
        path=path, name=name, data_dir=Path(data_dir), compose_project=project,
        module_paths=[(path.parent / x).resolve() for x in paths],
        enabled=enabled, answers=answers, core=core,
    )


def read_env(path) -> dict:
    """Read a KEY=VALUE .env file. Missing file -> {}. Values are never printed."""
    path = Path(path)
    if not path.is_file():
        return {}
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = _ENV_LINE.match(line)
        if not m:
            continue
        value = m.group(2).strip()
        if len(value) >= 2 and value[0] == value[-1] == "'":
            value = value[1:-1]          # single quotes: taken literally
        elif len(value) >= 2 and value[0] == value[-1] == '"':
            # Double quotes, as render's env_value writes them: \\ \" and $$ (Compose's literal $).
            value = re.sub(r'\\([\\"])|\$\$', lambda m: m.group(1) or "$", value[1:-1])
        out[m.group(1)] = value
    return out
