"""Load and check modules: one folder with a module.toml each (ADR-0003 §1-2)."""
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from . import versions
from .errors import CornerError, Problems
from .settings import check_schema

MODULE_ID = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")
KINDS = ("module", "hardware", "core")

# Top-level keys and tables a module.toml may hold. Anything else is a typo
# that would otherwise be ignored silently.
_TOP_KEYS = {
    "id", "name", "version", "kind", "core", "summary",
    "requires", "optional", "provides", "conflicts",
    "compose", "settings", "detect", "setup", "hub", "db", "host", "storage", "backup",
}
_TABLE_KEYS = {
    "compose": {"file", "ports"},
    "hub": {"mode", "entry", "api_aliases", "url", "panels"},
    "db": {"migrations"},
    "host": {"units"},
    "storage": {"media"},
    "backup": {"folders", "skip", "stays"},
}
# A media folder a module needs, relative to the install's media_dir (T-021):
# plain names joined by "/", no "." or "..".
_MEDIA_FOLDER = re.compile(r"^[A-Za-z0-9_-][A-Za-z0-9._ -]*(/[A-Za-z0-9_-][A-Za-z0-9._ -]*)*$")
# A path under the install's data folder that corner backup saves (T-042):
# always in apps/, where modules keep their own state.
_BACKUP_PATH = re.compile(r"^apps(/[A-Za-z0-9._ -]+)+$")
_SETUP_KEYS = {"id", "run", "interactive", "root", "before_start", "uses"}
_DETECT_METHODS = {"mdns", "ssdp", "http", "tcp", "mac-vendor"}
# A service module's address inside the compose network (D-019): plain http to
# one of its own services, port a number or "{setting.key}".
SERVICE_URL = re.compile(r"^http://([a-z0-9][a-z0-9_.-]*):(\d{1,5}|\{[A-Za-z0-9_.-]+\})$")
_PANEL_ID = re.compile(r"^[a-z][a-z0-9-]*$")
_PANEL_PATH = re.compile(r"^/[A-Za-z0-9._~!$&'()*+,;=:@%/?-]*$")


@dataclass
class Module:
    id: str
    name: str
    version: str
    kind: str
    core: str
    summary: str
    path: Path
    requires: list = field(default_factory=list)
    optional: list = field(default_factory=list)
    provides: list = field(default_factory=list)
    conflicts: list = field(default_factory=list)
    compose_file: Path | None = None
    ports: list = field(default_factory=list)
    settings: list = field(default_factory=list)   # schema entries, checked
    detect: list = field(default_factory=list)
    setup: list = field(default_factory=list)
    hub: dict = field(default_factory=dict)
    db: dict = field(default_factory=dict)
    host: dict = field(default_factory=dict)
    media: list = field(default_factory=list)      # [storage] media: folders under media_dir
    # [backup] (T-042): folders to save; in them, `skip` is left out (the app makes
    # it again) and `stays` is left out too, but a restore here keeps what's there.
    backup: dict = field(default_factory=dict)

    @property
    def schema(self):
        return {s["key"]: s for s in self.settings}

    @property
    def needs_root(self):
        return any(step.get("root") for step in self.setup)


def _str_list(data, key, where, problems):
    value = data.get(key, [])
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        problems.add(where, f"'{key}' must be a list of names")
        return []
    return value


def load_module(folder: Path) -> Module:
    """Read folder/module.toml and check it. Raises CornerError listing every problem."""
    folder = Path(folder)
    file = folder / "module.toml"
    where = str(file)
    try:
        with file.open("rb") as fh:
            data = tomllib.load(fh)
    except FileNotFoundError:
        raise CornerError(f"{where}: missing")
    except tomllib.TOMLDecodeError as exc:
        raise CornerError(f"{where}: not valid TOML ({exc})")

    p = Problems()
    for key in sorted(set(data) - _TOP_KEYS):
        p.add(where, f"unknown key '{key}'")

    mid = data.get("id")
    if not isinstance(mid, str) or not MODULE_ID.match(mid):
        p.add(where, "'id' must be lowercase letters, digits and dashes, e.g. 'tv-samsung'")
    elif mid != folder.name:
        p.add(where, f"'id' is '{mid}' but the folder is '{folder.name}'; they must match")

    for key in ("name", "summary"):
        if not isinstance(data.get(key), str) or not data.get(key).strip():
            p.add(where, f"'{key}' is required")
    if not versions.is_version(data.get("version")):
        p.add(where, "'version' must look like 1.0.0")
    kind = data.get("kind", "module")
    if kind not in KINDS:
        p.add(where, f"'kind' must be one of {', '.join(KINDS)}")
    core = data.get("core")
    try:
        versions.parse_range(core)
    except ValueError:
        p.add(where, "'core' must be a version range like \">=1.0 <2.0\"")

    lists = {k: _str_list(data, k, where, p) for k in ("requires", "optional", "provides", "conflicts")}

    for table, allowed in _TABLE_KEYS.items():
        value = data.get(table, {})
        if not isinstance(value, dict):
            p.add(where, f"'[{table}]' must be a table")
            continue
        for key in sorted(set(value) - allowed):
            p.add(where, f"unknown key '{key}' in [{table}]")

    compose = data.get("compose", {}) if isinstance(data.get("compose"), dict) else {}
    compose_file = None
    if "file" in compose:
        if not isinstance(compose["file"], str):
            p.add(where, "[compose] 'file' must be a file name")
        else:
            compose_file = (folder / compose["file"]).resolve()
            if folder.resolve() not in compose_file.parents:
                p.add(where, "[compose] 'file' must stay inside the module folder")
            elif not compose_file.is_file():
                p.add(where, f"[compose] file '{compose['file']}' not found")
    ports = compose.get("ports", [])
    if not isinstance(ports, list) or not all(
        (isinstance(x, int) and not isinstance(x, bool)) or isinstance(x, str) for x in ports
    ):
        p.add(where, "[compose] 'ports' must be a list of port numbers or \"{setting.key}\"")
        ports = []

    storage = data.get("storage", {}) if isinstance(data.get("storage"), dict) else {}
    media = storage.get("media", [])
    if not isinstance(media, list) or not all(isinstance(m, str) for m in media):
        p.add(where, "[storage] 'media' must be a list of folder names like [\"tv\", \"downloads/tv\"]")
        media = []
    for item in media:
        if not _MEDIA_FOLDER.match(item) or any(part in (".", "..") or part != part.strip() for part in item.split("/")):
            p.add(where, f"[storage] media folder '{item}' must be a plain relative path like \"downloads/tv\" "
                         "(no leading /, no . or .., no spaces at either end of a name)")

    backup = _check_backup(data.get("backup", {}), where, p)

    settings = data.get("settings", [])
    if not isinstance(settings, list):
        p.add(where, "'settings' must be [[settings]] entries")
        settings = []
    check_schema(settings, where, p)

    known_keys = {s.get("key") for s in settings if isinstance(s, dict)}
    types = {s.get("key"): s.get("type") for s in settings if isinstance(s, dict)}
    for item in ports:
        if isinstance(item, str):
            ref = _port_ref(item)
            if ref is None:
                p.add(where, f"[compose] port '{item}' must be a number or \"{{setting.key}}\"")
            elif ref not in known_keys:
                p.add(where, f"[compose] port '{item}' names an unknown setting")
            elif types[ref] not in ("port", "int"):
                p.add(where, f"[compose] port '{item}' must name a setting of type port or int")
        elif not 1 <= item <= 65535:
            p.add(where, f"[compose] port {item} is out of range")

    setup = data.get("setup", [])
    if not isinstance(setup, list):
        p.add(where, "'setup' must be [[setup]] entries")
        setup = []
    seen = set()
    for i, step in enumerate(setup, 1):
        if not isinstance(step, dict):
            p.add(where, f"setup step {i} must be a table")
            continue
        sw = f"{where} setup step {step.get('id', i)}"
        for key in sorted(set(step) - _SETUP_KEYS):
            p.add(sw, f"unknown key '{key}'")
        if not isinstance(step.get("id"), str) or not step["id"]:
            p.add(sw, "'id' is required")
        elif step["id"] in seen:
            p.add(sw, "duplicate id")
        else:
            seen.add(step["id"])
        run = step.get("run")
        if not isinstance(run, str) or not run:
            p.add(sw, "'run' is required")
        elif not (folder / run).resolve().is_file() or folder.resolve() not in (folder / run).resolve().parents:
            p.add(sw, f"'run' file '{run}' not found in the module folder")
        if "interactive" in step and not isinstance(step["interactive"], str):
            p.add(sw, "'interactive' must be the text shown to the user")
        if "root" in step and not isinstance(step["root"], bool):
            p.add(sw, "'root' must be true or false")
        if "before_start" in step:
            if not isinstance(step["before_start"], bool):
                p.add(sw, "'before_start' must be true or false")
            elif step["before_start"] and step.get("interactive"):
                p.add(sw, "a before_start step can't be interactive")
        # T-025: another module's secrets, only for a module this one names.
        uses = step.get("uses", [])
        if not isinstance(uses, list) or not all(isinstance(u, str) and u for u in uses):
            p.add(sw, "'uses' must be a list of module ids")
        else:
            named = set(lists["requires"]) | set(lists["optional"])
            for other in uses:
                if other == "core":   # its secrets (the Kuma login) are never handed to steps
                    p.add(sw, "'uses' can't name core: steps get only the Jellyfin key from it")
                elif other not in named:
                    p.add(sw, f"'uses' names '{other}', which isn't in requires or optional")

    detect = data.get("detect", [])
    if not isinstance(detect, list):
        p.add(where, "'detect' must be [[detect]] entries")
        detect = []
    for i, rule in enumerate(detect, 1):
        if not isinstance(rule, dict) or not isinstance(rule.get("id"), str):
            p.add(where, f"detect rule {i} needs an 'id'")
            continue
        if rule.get("method") not in _DETECT_METHODS:
            p.add(f"{where} detect {rule['id']}",
                  f"'method' must be one of {', '.join(sorted(_DETECT_METHODS))}")
        for target in (rule.get("fills") or {}):
            if target not in known_keys:
                p.add(f"{where} detect {rule['id']}", f"'fills' names unknown setting '{target}'")

    hub = data.get("hub", {}) if isinstance(data.get("hub"), dict) else {}
    mode = hub.get("mode", "builtin")
    if mode == "service":
        _check_service_hub(hub, data, known_keys, types, where, p)
    elif mode == "builtin":
        for key in ("url", "panels"):
            if key in hub:
                p.add(where, f"[hub] '{key}' is only for mode = \"service\"")
        if "entry" in hub:
            entry = hub["entry"]
            target = (folder / entry).resolve() if isinstance(entry, str) else None
            if target is None or not re.search(r"\.tsx?$", entry):
                p.add(where, "[hub] 'entry' must be a .ts or .tsx file in the module folder")
            elif folder.resolve() not in target.parents or not target.is_file():
                p.add(where, f"[hub] entry '{entry}' not found in the module folder")
        aliases = hub.get("api_aliases", [])
        if not isinstance(aliases, list) or not all(isinstance(a, str) and a.startswith("/api/") for a in aliases):
            p.add(where, "[hub] 'api_aliases' must be a list of paths starting with /api/")
    else:
        p.add(where, "[hub] 'mode' must be \"builtin\" or \"service\"")

    p.raise_if_any()
    return Module(
        id=mid, name=data["name"], version=data["version"], kind=kind, core=core,
        summary=data["summary"], path=folder.resolve(), compose_file=compose_file,
        ports=ports, settings=settings, detect=detect, setup=setup,
        hub=hub, db=data.get("db", {}), host=data.get("host", {}), media=media, backup=backup, **lists,
    )


def _check_backup(table, where, p):
    """[backup] (T-042): lists of paths under the data folder, `skip` and `stays` inside `folders`."""
    out = {"folders": [], "skip": [], "stays": []}
    if not isinstance(table, dict):
        return out   # already reported as "must be a table"
    for key in out:
        value = table.get(key, [])
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            p.add(where, f"[backup] '{key}' must be a list of paths like [\"apps/series\"]")
            continue
        for item in value:
            if not _BACKUP_PATH.match(item) or any(part in (".", "..") for part in item.split("/")):
                p.add(where, f"[backup] '{item}' must be a path in the data folder like \"apps/series\" "
                             "(no leading /, no . or ..)")
            elif key != "folders" and not any(item.startswith(f + "/") for f in out["folders"]):
                p.add(where, f"[backup] {key} '{item}' isn't inside one of its 'folders'")
            else:
                out[key].append(item)
    return out


def _check_service_hub(hub, data, known_keys, types, where, p):
    """[hub] mode = "service" (ADR-0003 §1, D-019): the module's own container
    serves its panels and API; the hub only proxies and frames them."""
    for key in ("entry", "api_aliases"):
        if key in hub:
            p.add(where, f"[hub] '{key}' is only for built-in modules; a service module serves its own UI and API")
    if data.get("db"):
        p.add(where, "[db] is only for built-in modules; a service module keeps its data in its own container")
    if not isinstance(data.get("compose"), dict) or "file" not in data["compose"]:
        p.add(where, "a service module needs a [compose] file: its container serves the panels and API")
    url = hub.get("url")
    m = SERVICE_URL.match(url) if isinstance(url, str) else None
    if m is None:
        p.add(where, "[hub] 'url' must look like \"http://<service>:<port>\", e.g. \"http://weather-web:8080\"")
    else:
        port = m.group(2)
        if port.startswith("{"):
            ref = port[1:-1]
            if ref not in known_keys:
                p.add(where, f"[hub] url port '{port}' names an unknown setting")
            elif types[ref] not in ("port", "int"):
                p.add(where, f"[hub] url port '{port}' must name a setting of type port or int")
        elif not 1 <= int(port) <= 65535:
            p.add(where, f"[hub] url port {port} is out of range")
    panels = hub.get("panels", [])
    if not isinstance(panels, list):
        p.add(where, "[hub] 'panels' must be a list like [{ id = \"main\", title = \"Weather\", path = \"/panel\" }]")
        panels = []
    seen = set()
    for i, panel in enumerate(panels, 1):
        pw = f"{where} [hub] panel {i}"
        if not isinstance(panel, dict):
            p.add(pw, "must be a table with id, title and path")
            continue
        for key in sorted(set(panel) - {"id", "title", "path"}):
            p.add(pw, f"unknown key '{key}'")
        pid = panel.get("id")
        if not isinstance(pid, str) or not _PANEL_ID.match(pid):
            p.add(pw, "'id' must be lowercase letters, digits and dashes")
        elif pid in seen:
            p.add(pw, f"duplicate id '{pid}'")
        else:
            seen.add(pid)
        title = panel.get("title")
        if not isinstance(title, str) or not title.strip() or len(title) > 60 or "\n" in title:
            p.add(pw, "'title' is required: one line, at most 60 characters")
        path = panel.get("path")
        if (not isinstance(path, str) or not _PANEL_PATH.match(path) or path.startswith("//")
                or ".." in path.split("?")[0].split("/")):
            p.add(pw, "'path' must start with / and stay on the module, e.g. \"/panel\"")


def service_url(module: Module, values: dict):
    """The [hub] url with a "{setting}" port filled in, or None if not a service module."""
    if module.hub.get("mode") != "service":
        return None
    m = SERVICE_URL.match(module.hub["url"])
    port = m.group(2)
    if port.startswith("{"):
        port = str(values.get(port[1:-1], ""))
    return f"http://{m.group(1)}:{port}"


def service_host(module: Module):
    """The service name in a service module's [hub] url."""
    m = SERVICE_URL.match(module.hub.get("url", ""))
    return m.group(1) if m else None


def _port_ref(text):
    m = re.fullmatch(r"\{([A-Za-z0-9_.-]+)\}", text)
    return m.group(1) if m else None


def scan(search_paths):
    """Find every module folder (one holding module.toml) under the given paths.

    Returns (found, broken): found = {id: Module}; broken = {folder name or id:
    [problems]} for modules that don't load or whose id was already found.
    """
    found, broken = {}, {}
    for base in search_paths:
        base = Path(base)
        if not base.is_dir():
            continue
        # A search path may be one module folder itself (core/, T-020) or hold module folders.
        folders = [base] if (base / "module.toml").is_file() else sorted(base.iterdir())
        for folder in folders:
            if not (folder / "module.toml").is_file():
                continue
            try:
                module = load_module(folder)
            except CornerError as exc:
                # core/ is its own search path, so key it by its id rather than its parent folder name.
                broken.setdefault("core" if folder == base and folder.name == "core" else folder.name, []).extend(exc.problems)
                continue
            if module.id in found:
                broken.setdefault(module.id, []).append(
                    f"{folder}: module '{module.id}' also found at {found[module.id].path}")
                continue
            found[module.id] = module
    return found, broken


def discover(search_paths) -> dict:
    """Like scan(), but any broken module is an error. Returns {id: Module}."""
    found, broken = scan(search_paths)
    if broken:
        raise CornerError([line for name in sorted(broken) for line in broken[name]])
    return found


def port_numbers(module: Module, values: dict) -> list:
    """The module's declared ports, with "{setting}" references filled in."""
    out = []
    for item in module.ports:
        if isinstance(item, int):
            out.append(item)
        else:
            value = values.get(_port_ref(item))
            if isinstance(value, int) and not isinstance(value, bool):
                out.append(value)
    return out
