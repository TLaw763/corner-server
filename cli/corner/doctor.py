"""`corner doctor`: check an install and say what to fix (T-021).

Each check gives ok, warn or fail with one plain line. Storage checks also run
at the start of `corner up`, which refuses to start when a disk is nearly full
(media shares brook's system disk with the OS, D-020).
"""
import json
import os
import shutil
from dataclasses import dataclass
from pathlib import Path

from .errors import CornerError
from .modules import port_numbers
from .render import CORE

LABELS = {"ok": "ok:  ", "warn": "warn:", "fail": "FAIL:"}
GB = 1024 ** 3
WARN_FREE_GB = 60   # defaults of [core] warn_free_gb (Clarence's mergerfs minfreespace)
FAIL_FREE_GB = 10   # and [core] min_free_gb: below this corner up refuses, the OS needs room too


@dataclass
class Finding:
    level: str  # "ok", "warn", "fail"
    message: str

    def line(self):
        return f"{LABELS[self.level]} {self.message}"


def _gb(n):
    return f"{n / GB:.0f} GB"


def media_dir(values):
    core = values.get(CORE) or {}
    return Path(core["media_dir"]) if core.get("media_dir") else None


def media_folders(ordered, values):
    """{folder: module id} the enabled modules need under media_dir."""
    out = {}
    for module in ordered:
        for folder in module.media:
            out.setdefault(folder, module.id)
    return out


def storage_checks(site, ordered, values, usage=shutil.disk_usage, media_tree=True):
    """Data folder, media folder, free space, and (media_tree) the modules'
    media folders: made, really folders, and on one filesystem (hardlinks).
    corner up leaves media_tree out: it makes those folders right after."""
    found = []
    core = values.get(CORE) or {}
    warn_free = core.get("warn_free_gb", WARN_FREE_GB) * GB
    fail_free = core.get("min_free_gb", FAIL_FREE_GB) * GB
    places = [("data folder", site.data_dir, "[site] data_dir")]
    media = media_dir(values)
    if media is not None:
        places.append(("media folder", media, "[core] media_dir"))
    seen_devices = {}
    for label, path, setting in places:
        if not path.is_dir():
            found.append(Finding("fail", f"{label} {path} doesn't exist: create it (owned by you) or change {setting}"))
            continue
        if not os.access(path, os.W_OK | os.X_OK):
            found.append(Finding("fail", f"{label} {path} isn't writable by you: "
                                         f"sudo chown {os.getuid()}:{os.getgid()} {path}"))
        else:
            found.append(Finding("ok", f"{label} {path}"))
        dev = path.stat().st_dev
        if dev in seen_devices:
            continue
        seen_devices[dev] = path
        free = usage(path).free
        if free < fail_free:
            found.append(Finding("fail", f"only {_gb(free)} free on the disk of {path}: free up space "
                                         f"(corner up won't start under {_gb(fail_free)}, [core] min_free_gb)"))
        elif free < warn_free:
            found.append(Finding("warn", f"{_gb(free)} free on the disk of {path}: under {_gb(warn_free)}, "
                                         "downloads may fill it"))
        else:
            found.append(Finding("ok", f"{_gb(free)} free on the disk of {path}"))

    if media_tree and media is not None and media.is_dir():
        folders = media_folders(ordered, values)
        for path in sorted({p for f in folders for p in blockers(media, f)}):
            found.append(Finding("fail", f"{path} is a file or a broken link where a media folder is needed: "
                                         "move it away"))
        missing = sorted(f for f in folders if not (media / f).exists() and not (media / f).is_symlink())
        if missing:
            found.append(Finding("warn", f"media folders not made yet: {', '.join(missing)} (corner up makes them)"))
        devices = {}
        for folder in folders:
            target = media / folder
            if target.is_dir():
                devices.setdefault(target.stat().st_dev, []).append(folder)
        if len(devices) > 1:
            groups = "; ".join(", ".join(sorted(v)) for v in devices.values())
            found.append(Finding("warn", f"media folders are on different disks ({groups}): "
                                         "downloads get copied into the library instead of hardlinked"))
    return found


def blockers(media, folder):
    """Paths on the way to media/folder that exist but aren't folders (a file
    copied in over Samba, a broken link): mkdir would fail on them."""
    out, path = [], Path(media)
    for part in Path(folder).parts:
        path = path / part
        if (path.exists() or path.is_symlink()) and not path.is_dir():
            out.append(path)
            break
    return out


def docker_reachable(runner):
    """(True, version) or (False, what to do). Never raises."""
    try:
        code, out = runner(["docker", "info", "--format", "{{.ServerVersion}}"])
    except CornerError as exc:   # not installed, or permission denied (not in the docker group yet)
        return False, exc.problems[0]
    if code != 0:
        return False, ("can't reach Docker: is it running, and is this user in the docker group? "
                       "(log out and in after host setup)")
    return True, out.strip()


def docker_checks(values, runner, docker_config=Path.home() / ".docker" / "config.json", reachable=None):
    found = []
    ok, detail = reachable if reachable is not None else docker_reachable(runner)
    found.append(Finding("ok", f"Docker {detail}") if ok else Finding("fail", detail))
    core = values.get(CORE) or {}
    image = core.get("hub_image", "")
    if image.startswith("ghcr.io/"):
        try:
            config = json.loads(docker_config.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            config = {}
        if "ghcr.io" in (config.get("auths") or {}) or "ghcr.io" in (config.get("credHelpers") or {}):
            found.append(Finding("ok", "logged in to ghcr.io (the hub image is private)"))
        elif config.get("credsStore"):
            found.append(Finding("ok", "Docker keeps logins in a credential store; can't see the ghcr.io login from here"))
        else:
            found.append(Finding("warn", "not logged in to ghcr.io: the hub image can't be pulled "
                                         "(docs/install/03-core.md §3)"))
    return found


def port_checks(ordered, values, ours, probe):
    found = []
    for module in ordered:
        for port in port_numbers(module, values[module.id]):
            if port in ours:
                continue
            if probe(port):
                found.append(Finding("fail", f"port {port} (for '{module.id}') is in use by another program"))
    if not found:
        found.append(Finding("ok", "ports free or held by this install"))
    return found


def worst(findings):
    levels = [f.level for f in findings]
    return "fail" if "fail" in levels else "warn" if "warn" in levels else "ok"
