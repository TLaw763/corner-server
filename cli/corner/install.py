"""Install, remove and re-check plugins: service modules added at runtime (D-019, T-015).

An installed module lives in the install's own modules folder,
<data_dir>/modules/<id>, next to site.toml and outside the repo checkout, so
updating corner-server never touches it. Installing doesn't start anything:
`corner render` and `docker compose up -d` do, as for every module.

Layout of <data_dir>/modules/:
    <id>/              installed modules (searched by every corner command)
    .previous/<id>/    the copy an upgrade or remove replaced (one per id)
    .staging/          unpacking area, cleaned up after each install
"""
import os
import shutil
import stat
import tempfile
import tomllib
import zipfile
from pathlib import Path

from . import core_version, versions
from .compose_rules import check_plugin, compose_config
from .errors import CornerError
from .modules import MODULE_ID, load_module, scan
from .settings import flatten

MAX_FILES = 2000
MAX_BYTES = 50 * 1024 * 1024
SKIP_DIRS = {".git", "__pycache__", "__MACOSX"}
# A plugin's data folder is <data_dir>/<id>, so these ids would hand it a
# folder the install itself uses.
RESERVED_IDS = {"modules", "backups", "hub", "core", "corner", "bridge"}


def installed_dir(site) -> Path:
    return Path(site.data_dir) / "modules"


# ---- unpacking -------------------------------------------------------------

class _Budget:
    def __init__(self):
        self.files = 0
        self.bytes = 0

    def add_file(self, name):
        self.files += 1
        if self.files > MAX_FILES:
            raise CornerError(f"more than {MAX_FILES} files: not a module (or not one we accept)")

    def add_bytes(self, n):
        self.bytes += n
        if self.bytes > MAX_BYTES:
            raise CornerError(f"more than {MAX_BYTES // (1024 * 1024)} MB unpacked: too big for a module")


def _safe_parts(name):
    """Split a zip member name into safe path parts, or raise."""
    if name.startswith("/") or "\\" in name or (len(name) > 1 and name[1] == ":"):
        raise CornerError(f"'{name}': absolute paths aren't allowed in a module zip")
    parts = [p for p in name.split("/") if p not in ("", ".")]
    if any(p == ".." for p in parts):
        raise CornerError(f"'{name}': '..' isn't allowed in a module zip")
    return parts


def extract_zip(zip_path, dest):
    """Unpack a module zip into dest: regular files and folders only."""
    budget = _Budget()
    dest = Path(dest)
    try:
        zf = zipfile.ZipFile(zip_path)
    except (zipfile.BadZipFile, OSError) as exc:
        raise CornerError(f"{zip_path}: not a readable zip ({exc})")
    with zf:
        for info in zf.infolist():
            parts = _safe_parts(info.filename)
            if not parts or parts[0] in SKIP_DIRS or any(p in SKIP_DIRS for p in parts):
                continue
            mode = info.external_attr >> 16
            if stat.S_ISLNK(mode):
                raise CornerError(f"'{info.filename}': links aren't allowed in a module")
            target = dest.joinpath(*parts)
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            if stat.S_IFMT(mode) not in (0, stat.S_IFREG):  # 0: zip tools that store no file type
                raise CornerError(f"'{info.filename}': only plain files are allowed in a module")
            budget.add_file(info.filename)
            target.parent.mkdir(parents=True, exist_ok=True)
            # Count real bytes, not the size the zip claims.
            with zf.open(info) as src, open(target, "xb") as out:
                while chunk := src.read(64 * 1024):
                    budget.add_bytes(len(chunk))
                    out.write(chunk)
            os.chmod(target, 0o755 if mode & 0o111 else 0o644)


def copy_folder(src, dest):
    """Copy a module folder: regular files and folders only, no links."""
    budget = _Budget()
    src, dest = Path(src), Path(dest)
    for root, dirs, files in os.walk(src, followlinks=False):
        rel = Path(root).relative_to(src)
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for d in dirs:
            if (Path(root) / d).is_symlink():
                raise CornerError(f"{Path(root) / d}: links aren't allowed in a module")
            (dest / rel / d).mkdir(parents=True, exist_ok=True)
        for f in sorted(files):
            path = Path(root) / f
            info = path.lstat()
            if stat.S_ISLNK(info.st_mode):
                raise CornerError(f"{path}: links aren't allowed in a module")
            if not stat.S_ISREG(info.st_mode):
                raise CornerError(f"{path}: only plain files are allowed in a module")
            budget.add_file(str(path))
            budget.add_bytes(info.st_size)
            target = dest / rel / f
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
            os.chmod(target, 0o755 if info.st_mode & 0o111 else 0o644)


def _module_root(folder):
    """The folder holding module.toml: the top, or its only subfolder."""
    if (folder / "module.toml").is_file():
        return folder
    subs = [p for p in folder.iterdir() if p.is_dir()]
    if len(subs) == 1 and (subs[0] / "module.toml").is_file():
        return subs[0]
    raise CornerError("no module.toml at the top of the module (or in its only folder)")


def stage(source, staging_root):
    """Unpack or copy `source` into a new folder under staging_root.

    Returns (work folder to delete afterwards, module folder named after its id).
    """
    source = Path(source)
    staging_root.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=staging_root))
    try:
        raw = work / "raw"
        raw.mkdir()
        if source.is_dir():
            copy_folder(source, raw)
        elif source.is_file():
            extract_zip(source, raw)
        else:
            raise CornerError(f"{source}: no such folder or zip")
        root = _module_root(raw)
        try:
            with (root / "module.toml").open("rb") as fh:
                mid = tomllib.load(fh).get("id")
        except tomllib.TOMLDecodeError as exc:
            raise CornerError(f"module.toml: not valid TOML ({exc})")
        if not isinstance(mid, str) or not MODULE_ID.match(mid):
            raise CornerError("module.toml: 'id' must be lowercase letters, digits and dashes")
        (work / "pkg").mkdir()
        folder = work / "pkg" / mid
        os.rename(root, folder)
        return work, folder
    except BaseException:
        shutil.rmtree(work, ignore_errors=True)
        raise


# ---- checks ----------------------------------------------------------------

def check_installable(module, site, repo_paths, loader=compose_config):
    """Everything that must hold before a module may be installed. Raises CornerError."""
    problems = []
    where = f"module '{module.id}'"
    if module.kind != "module":
        problems.append(f"{where}: is a '{module.kind}' profile; only modules can be installed")
    if module.hub.get("entry"):
        problems.append(f"{where}: has a built-in hub part ([hub] entry); that needs a new hub release. "
                        "Only service modules ([hub] mode = \"service\") can be installed")
    if module.setup:
        problems.append(f"{where}: has [[setup]] steps, which would run on the server itself; "
                        "a plugin does its setup inside its own container")
    if module.host:
        problems.append(f"{where}: has [host] units, which change the server itself; plugins can't")
    if module.id in RESERVED_IDS:
        problems.append(f"{where}: '{module.id}' is a name the server uses itself; pick another id")
    if (module.path / ".env").exists():
        problems.append(f"{where}: has a .env file; settings go in module.toml, secrets in the server's .env")
    if not versions.satisfies(core_version(), module.core):
        problems.append(f"{where}: needs core {module.core}, this server has {core_version()}")
    repo_modules, _ = scan(repo_paths)
    if module.id in repo_modules:
        problems.append(f"{where}: corner-server already has a module called '{module.id}' "
                        f"({repo_modules[module.id].path})")
    available, _ = scan(list(repo_paths) + [installed_dir(site)])
    names = {module.id, *module.provides}
    for other in available.values():
        names |= {other.id, *other.provides}
    for need in module.requires:
        if need not in names:
            problems.append(f"{where}: requires '{need}', which this server doesn't have; install that first")
    if problems:
        raise CornerError(problems)
    answers = flatten(site.answers.get(module.id, {}), module.schema)
    check_plugin(module, data_dir=site.data_dir, site_name=site.name, answers=answers, loader=loader)


# ---- site.toml -------------------------------------------------------------

def enable_in_site(site, mid):
    """Turn a module on by appending an empty [modules.<id>] table to site.toml.

    Returns a message. Leaves the file alone if the module is already named,
    and keeps a copy of the old file as site.toml.bak.
    """
    path = Path(site.path)
    if mid in site.answers:
        return f"site.toml already has [modules.{mid}]; left it as it is"
    text = path.read_text(encoding="utf-8")
    new = text + ("" if text.endswith("\n") or not text else "\n") + f"\n[modules.{mid}]\n"
    try:
        tomllib.loads(new)
    except tomllib.TOMLDecodeError as exc:
        raise CornerError(f"{path}: couldn't add [modules.{mid}] safely ({exc}); add it by hand")
    shutil.copy2(path, path.with_name(path.name + ".bak"))
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(new, encoding="utf-8")
    os.chmod(tmp, stat.S_IMODE(path.stat().st_mode))
    os.replace(tmp, path)
    return f"turned on in {path} (old copy: {path.name}.bak)"


# ---- commands --------------------------------------------------------------

def install(source, site, repo_paths, *, upgrade=False, enable=False, loader=compose_config):
    """Check and install a module from a folder or zip. Returns lines to print."""
    base = installed_dir(site)
    base.mkdir(parents=True, exist_ok=True)
    work, staged = stage(source, base / ".staging")
    try:
        module = load_module(staged)
        check_installable(module, site, repo_paths, loader=loader)
        target = base / module.id
        lines = []
        if target.exists():
            if not upgrade:
                old = load_module(target).version if (target / "module.toml").is_file() else "?"
                raise CornerError(f"'{module.id}' {old} is already installed; "
                                  f"use --upgrade to replace it with {module.version}")
            previous = base / ".previous" / module.id
            previous.parent.mkdir(exist_ok=True)
            if previous.exists():
                shutil.rmtree(previous)
            os.rename(target, previous)
            try:
                os.rename(staged, target)
            except OSError:
                os.rename(previous, target)
                raise
            lines.append(f"upgraded {module.id} to {module.version} (previous copy in {previous})")
        else:
            os.rename(staged, target)
            lines.append(f"installed {module.id} {module.version} in {target}")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    if enable:
        lines.append(enable_in_site(site, module.id))
    if enable or module.id in site.enabled:
        lines.append(f"next: corner render --site {site.path}")
        lines.append(f"then: docker compose --env-file {site.path.parent / 'corner.env'} "
                     f"-f {site.path.parent / 'compose.generated.yml'} up -d")
    else:
        lines.append(f"turn it on: add [modules.{module.id}] to {site.path} (or install with --enable), "
                     "then corner render")
    return lines


def remove(mid, site, repo_paths):
    """Move an installed module out to .previous/. Returns lines to print."""
    base = installed_dir(site)
    target = base / mid
    if not MODULE_ID.match(mid) or not (target / "module.toml").is_file():
        repo_modules, _ = scan(repo_paths)
        if mid in repo_modules:
            raise CornerError(f"'{mid}' is part of corner-server, not an installed plugin; "
                              f"turn it off in {site.path} instead")
        raise CornerError(f"no installed module '{mid}' in {base}")
    if mid in site.answers:
        raise CornerError(f"{site.path} still has [modules.{mid}]: remove that table first, "
                          "run corner render and docker compose up -d --remove-orphans, then try again")
    previous = base / ".previous" / mid
    previous.parent.mkdir(exist_ok=True)
    if previous.exists():
        shutil.rmtree(previous)
    os.rename(target, previous)
    data = Path(site.data_dir) / mid
    lines = [f"removed {mid} (copy kept in {previous})"]
    if data.exists():
        lines.append(f"its data folder {data} is kept; delete it yourself if you don't need it")
    lines.append(f"its Docker volumes (if any) are kept: docker volume ls --filter "
                 f"label=com.docker.compose.project={site.compose_project}")
    return lines


def check_installed(mid, site, repo_paths, loader=compose_config):
    """Re-run the install checks on an installed module. Returns lines to print."""
    target = installed_dir(site) / mid
    if not MODULE_ID.match(mid) or not (target / "module.toml").is_file():
        raise CornerError(f"no installed module '{mid}' in {installed_dir(site)}")
    module = load_module(target)
    # The module is already in the installed folder, so leave it out of the id clash check.
    check_installable(module, site, repo_paths, loader=loader)
    return [f"ok: {mid} {module.version} passes the plugin checks"]
