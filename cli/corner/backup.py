"""`corner backup` and `corner restore` (T-042, D-032): copies of the install's
settings and app databases, on the install itself.

A backup is one owner-only .tar.gz in <data_dir>/backups/ holding site.toml,
the installed plugins and the folders modules name in [backup], while the
services keep running. SQLite databases are copied with SQLite's own online
backup and checked; copying a live database file directly can give a damaged
copy. Media and .env are never in it: secrets stay where the apps read them.

    backups/nightly-2026-12-24_041500.tar.gz    manifest.json first, then the files
    backups/before-restore-2026-12-25_090000/   what a restore replaced (`--undo` puts it back)
    backups/.tmp-…                              work in progress; a leftover is cleared by the next run
"""
import contextlib
import errno
import fcntl
import io
import json
import os
import re
import shutil
import sqlite3
import stat
import tarfile
import tempfile
import time
import zlib
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from . import core_version
from .doctor import GB, Finding
from .errors import CornerError
from .install import installed_dir
from .site import load_site

SCHEMA = 1
MANIFEST = "manifest.json"
SITE_FILE = "site.toml"
PLUGINS = "modules"
OLD_HOURS = 48              # doctor and /admin warn when the last backup is older
COPY_LIMIT = 15 * 60        # seconds one database may keep the copy waiting
# What a manifest may name; anything else in a restore is refused.
_ENTRY = re.compile(r"^(site\.toml|modules|apps(/[A-Za-z0-9._ -]+)+)$")
_SQLITE = b"SQLite format 3\0"
# integrity_check also reports rows that break the app's own rules. That's the
# app's business and the copy is as good as the original: not damage.
_NOT_DAMAGE = re.compile(r"^(NULL value in |CHECK constraint failed|\w+ value in )")
# Ours can't check an index whose sort order or type only the app knows.
_CANT_CHECK = re.compile(r"no such (collation sequence|module|function)|unknown tokenizer")
_READ_ERRORS = (tarfile.TarError, EOFError, zlib.error, OSError)


def backups_dir(site):
    return Path(site.data_dir) / "backups"


def human(n):
    return f"{n / GB:.1f} GB" if n >= GB else f"{max(1, round(n / 1024 ** 2))} MB"


@contextlib.contextmanager
def locked(site):
    """The backups folder, owner-only, for one backup or restore at a time."""
    folder = backups_dir(site)
    folder.mkdir(mode=0o700, exist_ok=True)
    os.chmod(folder, 0o700)
    with open(folder / ".lock", "w", encoding="utf-8") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise CornerError("another backup or restore is running: wait for it to finish")
        for left in folder.glob(".tmp-*"):   # a run that was cut off
            shutil.rmtree(left, ignore_errors=True)
        yield folder


# ---- what goes in ----------------------------------------------------------

def entries_for(site, modules):
    """What to save: site.toml, installed plugins, then each module's [backup]
    folders that exist. Modules turned off count too: their data is still here."""
    out = [{"path": SITE_FILE, "module": "site", "skip": [], "stays": []}]
    if installed_dir(site).is_dir():
        out.append({"path": PLUGINS, "module": "plugins",
                    "skip": [f"{PLUGINS}/.staging", f"{PLUGINS}/.previous"], "stays": []})
    for module in modules:
        for folder in module.backup.get("folders", []):
            if (site.data_dir / folder).is_dir():
                inside = {key: [p for p in module.backup[key] if p.startswith(folder + "/")]
                          for key in ("skip", "stays")}
                out.append({"path": folder, "module": module.id, **inside})
    return out


def live_path(site, rel):
    """Where an entry lives on this install."""
    return Path(site.path) if rel == SITE_FILE else Path(site.data_dir) / rel


def is_database(path):
    with open(path, "rb") as fh:
        return fh.read(len(_SQLITE)) == _SQLITE


def scan_entry(site, entry):
    """(folders, files, databases, notes) of one entry, as paths relative to the
    data folder. Links and sockets are left out; links with a note."""
    root = live_path(site, entry["path"])
    if root.is_file():
        return [], [entry["path"]], [], []
    left_out = set(entry["skip"]) | set(entry["stays"])
    folders, files, databases, notes = [], [], [], []

    def failed(exc):
        if not isinstance(exc, FileNotFoundError):   # gone since it was listed: an app tidied up
            raise CornerError(f"{exc.filename}: can't be read ({exc.strerror}), so this backup would be incomplete")

    for here, dirs, names in os.walk(root, onerror=failed):
        rel = Path(entry["path"]) / Path(here).relative_to(root)
        folders.append(rel.as_posix())
        for name in sorted(dirs):
            if (Path(here) / name).is_symlink() and (rel / name).as_posix() not in left_out:
                notes.append(f"{rel / name} is a link: left out")
        dirs[:] = sorted(d for d in dirs
                         if (rel / d).as_posix() not in left_out and not (Path(here) / d).is_symlink())
        found = set()
        plain = []
        for name in sorted(names):
            path = Path(here) / name
            if (rel / name).as_posix() in left_out:
                if name.endswith((".db", ".sqlite", ".sqlite3")):
                    found.add(name)   # its -wal and -shm are left out with it
                continue
            try:
                mode = path.lstat().st_mode
                if stat.S_ISLNK(mode):
                    notes.append(f"{rel / name} is a link: left out")
                elif stat.S_ISREG(mode):
                    # A brand-new database can still be empty, with everything in its -wal.
                    if is_database(path) or (name + "-wal") in names:
                        found.add(name)
                        databases.append((rel / name).as_posix())
                    else:
                        plain.append(name)
            except FileNotFoundError:
                continue
            except OSError as exc:
                failed(exc)
        partners = {n + end for n in found for end in ("-wal", "-shm", "-journal")}
        files += [(rel / n).as_posix() for n in plain if n not in partners]
    return folders, files, databases, notes


def size_of(path):
    try:
        return path.stat().st_size
    except FileNotFoundError:
        return 0


# ---- databases -------------------------------------------------------------

def copy_database(src, dest, limit=COPY_LIMIT, clock=time.monotonic):
    """Copy a database that may be in use, then check the copy. Returns a note
    or None; raises CornerError when it can't be copied or is damaged."""
    deadline = clock() + limit

    def progress(status, remaining, total):
        if clock() > deadline:
            raise CornerError(f"{src}: still locked by its app after {limit // 60} minutes; try again later")

    dest.parent.mkdir(parents=True, exist_ok=True)
    source = target = None
    try:
        source = sqlite3.connect(f"file:{quote(str(src))}?mode=ro", uri=True, timeout=30)
        target = sqlite3.connect(dest)
        source.backup(target, progress=progress)   # all pages in one read, so nothing changes halfway
        try:
            # It stops at 100 rows unless told otherwise, and those could all be the harmless kind.
            rows = (str(row[0]) for row in target.execute("PRAGMA integrity_check(100000000)"))
            bad = next((r for r in rows if r != "ok" and not _NOT_DAMAGE.match(r)), None)
        except sqlite3.OperationalError as exc:
            if _CANT_CHECK.search(str(exc)):
                return f"copied but not fully checked ({exc})"
            raise
        if bad:
            raise CornerError(f"{src}: this database is damaged ({bad.splitlines()[0]}), so nothing was saved; "
                              "older backups are untouched (corner backup --list)")
        return None
    except sqlite3.Error as exc:
        raise CornerError(f"{src}: couldn't copy this database ({exc}), so nothing was saved; "
                          "older backups are untouched (corner backup --list)")
    finally:
        for conn in (target, source):
            if conn is not None:
                conn.close()


# ---- making one ------------------------------------------------------------

def _add_bytes(tar, name, fileobj, size, mode, mtime):
    info = tarfile.TarInfo(name)
    info.size, info.mode, info.mtime = size, mode & 0o777, int(mtime)
    tar.addfile(info, fileobj)


def _add_file(tar, name, path):
    """Add a file that may be changing: what is read once is what goes in."""
    try:
        with open(path, "rb") as src, tempfile.SpooledTemporaryFile(max_size=8 * 1024 * 1024) as copy:
            info = os.fstat(src.fileno())
            shutil.copyfileobj(src, copy)
            size = copy.tell()
            copy.seek(0)
            _add_bytes(tar, name, copy, size, info.st_mode, info.st_mtime)
    except FileNotFoundError:
        pass   # an app removed it since it was listed


def _write_archive(site, archive, manifest, found, stage):
    fd = os.open(archive, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as raw:
        with tarfile.open(fileobj=raw, mode="w:gz", compresslevel=6) as tar:
            text = json.dumps(manifest, indent=2).encode()
            _add_bytes(tar, MANIFEST, io.BytesIO(text), len(text), 0o600, time.time())
            for folders, files, databases, _ in found:
                for rel in folders:
                    info = tarfile.TarInfo(rel)
                    info.type = tarfile.DIRTYPE
                    try:
                        info.mode = live_path(site, rel).stat().st_mode & 0o777
                    except FileNotFoundError:
                        continue
                    tar.addfile(info)
                for rel in files:
                    _add_file(tar, rel, live_path(site, rel))
                for rel in databases:
                    with open(stage / "db" / rel, "rb") as fh:
                        _add_bytes(tar, rel, fh, os.fstat(fh.fileno()).st_size,
                                   live_path(site, rel).stat().st_mode, time.time())
        raw.flush()
        os.fsync(raw.fileno())


def make(site, modules, *, kind="manual", min_free_gb=10, now=None, usage=shutil.disk_usage, say=print):
    """Save this install. Returns the new archive's path. The archive gets its
    name only after it has been read back whole."""
    now = now or datetime.now().astimezone()
    with locked(site) as folder:
        entries = entries_for(site, modules)
        found = [scan_entry(site, e) for e in entries]
        notes, plain_bytes, db_bytes = [], 0, 0
        for entry, (_, files, databases, more) in zip(entries, found):
            notes += more
            plain = sum(size_of(live_path(site, r)) for r in files)
            dbs = sum(size_of(live_path(site, r)) + size_of(live_path(site, r + "-wal")) for r in databases)
            entry.update(bytes=plain + dbs, databases=len(databases))
            plain_bytes, db_bytes = plain_bytes + plain, db_bytes + dbs
        need = plain_bytes + 2 * db_bytes   # databases are copied first, then packed
        free = usage(folder).free
        if free - need < min_free_gb * GB:
            raise CornerError(f"not enough room: this backup needs up to {human(need)}, {human(free)} is free and "
                              f"{min_free_gb} GB must stay free ([core] min_free_gb)")
        stage = Path(tempfile.mkdtemp(dir=folder, prefix=".tmp-"))   # owner-only
        try:
            for _, _, databases, _ in found:
                for rel in databases:
                    note = copy_database(live_path(site, rel), stage / "db" / rel)
                    if note:
                        notes.append(f"{rel}: {note}")
            manifest = {
                "schema": SCHEMA, "made": now.astimezone(timezone.utc).isoformat(timespec="seconds"),
                "kind": kind, "core": core_version(), "site": site.name, "notes": notes,
                "entries": [{k: v for k, v in e.items() if k != "skip"} for e in entries],
            }
            archive = stage / "backup.tar.gz"
            _write_archive(site, archive, manifest, found, stage)
            _, members = read_archive(archive)
            lost = [r for _, _, databases, _ in found for r in databases if r not in members]
            if lost:
                raise CornerError(f"the new backup lacks {lost[0]}, so it wasn't kept; try again")
            final = folder / f"{kind}-{now:%Y-%m-%d_%H%M%S}.tar.gz"
            if final.exists():
                raise CornerError(f"{final.name} exists already: wait a second and try again")
            os.rename(archive, final)
        finally:
            shutil.rmtree(stage, ignore_errors=True)
    for entry in entries:
        say(f"  {entry['path']:32} {human(entry['bytes'])}"
            + (f", {entry['databases']} database{'s' if entry['databases'] != 1 else ''}" if entry["databases"] else ""))
    for note in notes:
        say(f"warn: {note}")
    say(f"saved {final} ({human(final.stat().st_size)})")
    return final


# ---- reading them ----------------------------------------------------------

def _manifest(data, where):
    """A manifest's content, checked: it decides which paths a restore replaces."""
    try:
        manifest = json.loads(data)
        ok = manifest["schema"] == SCHEMA and isinstance(manifest["made"], str) and bool(manifest["entries"])
        datetime.fromisoformat(manifest["made"])
        for entry in manifest["entries"]:
            paths = [entry["path"], *entry.get("stays", [])]
            ok = ok and all(_ENTRY.match(p) and not {".", ".."} & set(p.split("/")) for p in paths)
            ok = ok and all(p.startswith(entry["path"] + "/") for p in paths[1:])
        names = [e["path"] for e in manifest["entries"]]
        ok = ok and not any(a == b or b.startswith(a + "/") for i, a in enumerate(names)
                            for j, b in enumerate(names) if i != j)
    except (ValueError, KeyError, TypeError, AttributeError):
        ok = False
    if not ok:
        raise CornerError(f"{where}: not a corner backup, or one this version can't read")
    return manifest


def _members(tar, where):
    """(manifest, then each member) of an archive; refuses anything but plain
    files and folders inside the entries the manifest names."""
    first = tar.next()
    if first is None or first.name != MANIFEST or not first.isreg():
        raise CornerError(f"{where}: not a corner backup")
    manifest = _manifest(tar.extractfile(first).read(), where)
    yield manifest
    names = [e["path"] for e in manifest["entries"]]
    while (member := tar.next()) is not None:
        parts = member.name.split("/")
        if (not (member.isreg() or member.isdir()) or {"", ".", ".."} & set(parts)
                or not any(member.name == n or member.name.startswith(n + "/") for n in names)):
            raise CornerError(f"{where}: holds '{member.name}', which a corner backup never does")
        yield member


def read_archive(path, dest=None):
    """Read an archive to its end, so a cut-off or damaged one is found out, and
    unpack it into `dest` when given. Returns (manifest, member names)."""
    names = set()
    try:
        with tarfile.open(path, "r:gz") as tar:
            members = _members(tar, path)
            manifest = next(members)
            for member in members:
                names.add(member.name)
                target = dest / member.name if dest else None
                if member.isdir():
                    if target:
                        target.mkdir(parents=True, exist_ok=True)
                        os.chmod(target, member.mode & 0o777 | 0o700)
                    continue
                src = tar.extractfile(member)
                if target is None:
                    while src.read(1024 * 1024):
                        pass
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with open(target, "xb") as out:
                    shutil.copyfileobj(src, out)
                os.chmod(target, member.mode & 0o777)
                os.utime(target, (member.mtime, member.mtime))
            # tarfile stops at its own end mark. gzip's checksum of everything is
            # after that, so read on or a cut-off or changed file goes unnoticed.
            while tar.fileobj.read(1024 * 1024):
                pass
    except _READ_ERRORS as exc:
        raise CornerError(f"{path}: this backup can't be read ({exc})")
    return manifest, names


def listing(site):
    """Every backup, newest first: {name, path, bytes, manifest}, manifest None
    when it can't be read. Reads only each file's start."""
    out = []
    for path in backups_dir(site).glob("*.tar.gz"):
        try:
            with tarfile.open(path, "r:gz") as tar:
                manifest = next(_members(tar, path))
        except (CornerError, *_READ_ERRORS):
            manifest = None
        out.append({"name": path.name.removesuffix(".tar.gz"), "path": path, "bytes": size_of(path), "manifest": manifest})
    return sorted(out, key=lambda b: (made(b) or datetime.min.replace(tzinfo=timezone.utc), b["name"]), reverse=True)


def made(backup):
    return datetime.fromisoformat(backup["manifest"]["made"]) if backup["manifest"] else None


def set_aside(site):
    """What restores replaced, newest first: [(folder, manifest)]."""
    out = []
    for folder in backups_dir(site).glob("before-restore-*"):
        with contextlib.suppress(OSError, CornerError):
            out.append((folder, _manifest((folder / MANIFEST).read_text(encoding="utf-8"), folder)))
    return sorted(out, key=lambda item: (item[1]["made"], item[0].name), reverse=True)


def print_list(site, say=print):
    backups, aside = listing(site), set_aside(site)
    if not backups:
        say("no backups yet: corner backup makes one")
    for b in backups:
        when = made(b)
        what = f"{when.astimezone():%a %d %b %Y %H:%M}" if when else "can't be read"
        notes = len(b["manifest"]["notes"]) if when else 0
        say(f"{b['name']:32} {what:24} {human(b['bytes']):>8}" + (f"  {notes} left out or unchecked" if notes else ""))
    if backups:
        say("put one back: corner restore <name>")
    for folder, _ in aside:
        say(f"replaced by a restore, kept: {folder} (delete it when you're sure you don't need it)")
    if aside:
        say("undo the latest restore: corner restore --undo")


# ---- how many to keep ------------------------------------------------------

def to_keep(times, daily, weekly):
    """Which of these times to keep: the last one of each of the newest `daily`
    days and `weekly` weeks that have any. Days without a backup don't count, so
    a server that was off for a month keeps what it has."""
    keep, days, weeks = set(), set(), set()
    for t in sorted(times, reverse=True):
        local = t.astimezone()
        day, week = local.date(), local.isocalendar()[:2]
        if day not in days and len(days) < daily:
            days.add(day)
            keep.add(t)
        if week not in weeks and len(weeks) < weekly:
            weeks.add(week)
            keep.add(t)
    return keep


def prune(site, daily, weekly, say=print):
    """Remove nightly backups past what's kept. One made by hand stays until its
    owner deletes it, and so does a file that can't be read."""
    nightly = [b for b in listing(site) if b["manifest"] and b["manifest"]["kind"] == "nightly"]
    keep = to_keep([made(b) for b in nightly], daily, weekly)
    for b in nightly:
        if made(b) not in keep:
            b["path"].unlink()
            say(f"removed old backup {b['name']}")


# ---- restoring -------------------------------------------------------------

def find(site, name):
    """A backup by its name in the list, or by the path of a copied file."""
    if "/" in name:
        path = Path(name)
    else:
        path = backups_dir(site) / (name if name.endswith(".tar.gz") else f"{name}.tar.gz")
    if not path.is_file():
        raise CornerError(f"no backup '{name}': corner backup --list shows them")
    return path


def _keep_here(old, new):
    """Give the restored folder what stays on this machine (`stays`), without
    taking it from the replaced one: hard links, so no time and no space."""
    if old.is_symlink():
        new.parent.mkdir(parents=True, exist_ok=True)
        new.symlink_to(os.readlink(old))
    elif old.is_dir():
        for here, dirs, names in os.walk(old):
            target = new / Path(here).relative_to(old)
            target.mkdir(parents=True, exist_ok=True)
            for name in names:
                _link(Path(here) / name, target / name)
    elif old.is_file():
        new.parent.mkdir(parents=True, exist_ok=True)
        _link(old, new)


def _link(old, new):
    if os.path.lexists(new):
        return
    try:
        os.link(old, new, follow_symlinks=False)
    except OSError:
        shutil.copy2(old, new, follow_symlinks=False)


def _move(src, dst):
    """Rename; a file (site.toml may live apart from the data folder) can also
    go to another disk, by a copy that only takes its name once it's complete."""
    try:
        os.rename(src, dst)
    except OSError as exc:
        if exc.errno != errno.EXDEV or not Path(src).is_file():
            raise
        half = Path(dst).with_name(f".{Path(dst).name}.moving")
        shutil.copy2(src, half)
        os.replace(half, dst)
        os.unlink(src)


def _check_movable(site, entries, folder):
    """Folders are swapped by renaming, which only works on one disk. Found out
    before the services stop, not after."""
    here = folder.stat().st_dev
    for entry in entries:
        live = live_path(site, entry["path"])
        if entry["path"] == SITE_FILE or live.is_symlink() or not live.is_dir():
            continue
        if live.stat().st_dev != here or os.path.ismount(live):
            raise CornerError(f"{live} is on another disk than {folder}, so corner can't swap it; nothing was changed")


def swap(site, entries, stage, before):
    """Move what's there to `before`, and what's in `stage` into place. All or
    nothing: if a move fails, the ones already made are taken back."""
    moves = []

    def move(src, dst):
        dst.parent.mkdir(parents=True, exist_ok=True)
        _move(src, dst)
        moves.append((src, dst))

    try:
        for entry in entries:
            live, new, aside = live_path(site, entry["path"]), stage / entry["path"], before / entry["path"]
            if not new.exists() and entry.get("had", True):
                continue   # undoing a restore that never got to this one
            if os.path.lexists(live):
                move(live, aside)
            if new.exists():
                move(new, live)
                for rel in entry.get("stays", []):
                    _keep_here(before / rel, live_path(site, rel))
    except OSError as exc:
        for src, dst in reversed(moves):
            _move(dst, src)
        (before / MANIFEST).unlink(missing_ok=True)   # nothing in it to undo
        raise CornerError(f"couldn't put the backup in place ({exc}); everything is as it was")


def _begin(folder, entries, restored, site, now):
    """The folder for what gets replaced, its manifest written first so that a
    restore cut off halfway can still be undone."""
    before = folder / f"before-restore-{now:%Y-%m-%d_%H%M%S}"
    before.mkdir(mode=0o700)
    manifest = {"schema": SCHEMA, "made": now.astimezone(timezone.utc).isoformat(), "kind": "before-restore",
                "restored": restored, "notes": [],
                "entries": [{"path": e["path"], "had": os.path.lexists(live_path(site, e["path"]))} for e in entries]}
    (before / MANIFEST).write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return before


def _check_fits(site, stage):
    """The backup's site.toml must be one for this data folder."""
    restored = stage / SITE_FILE
    if not restored.is_file():
        return
    # Read as if it were already in place: data_dir defaults to its own folder.
    try:
        theirs = load_site(restored).data_dir
    except CornerError as exc:
        raise CornerError(["the backup's site.toml can't be used:"] + exc.problems)
    if theirs.resolve() not in (Path(site.data_dir).resolve(), stage.resolve()) or (
            theirs.resolve() == stage.resolve() and Path(site.path).parent.resolve() != Path(site.data_dir).resolve()):
        raise CornerError(f"this backup is from an install whose data folder is {theirs}, this one's is "
                          f"{site.data_dir}: restore it with a site.toml that says data_dir = \"{theirs}\"")


def restore(site, archive, *, stop, confirm, min_free_gb=10, now=None, usage=shutil.disk_usage, say=print):
    """Put a backup back. Everything is unpacked and checked before `stop` stops
    the services. Returns the folder with what was replaced, or None if not confirmed."""
    now = now or datetime.now().astimezone()
    with locked(site) as folder:
        stage = Path(tempfile.mkdtemp(dir=folder, prefix=".tmp-"))
        try:
            with tarfile.open(archive, "r:gz") as tar:
                manifest = next(_members(tar, archive))
            need, free = sum(int(e.get("bytes", 0)) for e in manifest["entries"]), usage(folder).free
            if free - need < min_free_gb * GB:
                raise CornerError(f"not enough room: this backup unpacks to {human(need)}, {human(free)} is free and "
                                  f"{min_free_gb} GB must stay free ([core] min_free_gb)")
            read_archive(archive, stage)
            _check_fits(site, stage)
            _check_movable(site, manifest["entries"], folder)
            when = datetime.fromisoformat(manifest["made"]).astimezone()
            say(f"This puts back everything saved on {when:%a %d %b %Y at %H:%M}:")
            for entry in manifest["entries"]:
                say(f"  {entry['path']}")
            say("Anything changed since then (watch history, requests, settings) goes back too. "
                "Media files aren't touched. The services stop for a few minutes.")
            if not confirm():
                return None
            stop()
            before = _begin(folder, manifest["entries"], Path(archive).name, site, now)
            swap(site, manifest["entries"], stage, before)
        except _READ_ERRORS as exc:
            raise CornerError(f"{archive}: couldn't restore this backup ({exc})")
        finally:
            shutil.rmtree(stage, ignore_errors=True)
    say(f"put back {Path(archive).name}; what it replaced is in {before} (corner restore --undo puts that back)")
    return before


def undo(site, *, stop, confirm, now=None, say=print):
    """Put back what the latest restore replaced. What's there now is kept the
    same way, so undoing twice is the restore again."""
    now = now or datetime.now().astimezone()
    with locked(site) as folder:
        aside = set_aside(site)
        if not aside:
            raise CornerError("no restore to undo")
        source, manifest = aside[0]
        _check_movable(site, manifest["entries"], folder)
        say(f"This undoes the restore of {manifest['restored']}: settings and app data go back to what they were "
            "just before it. The services stop for a few minutes.")
        if not confirm():
            return None
        stop()
        before = _begin(folder, manifest["entries"], manifest["restored"], site, now)
        swap(site, manifest["entries"], source, before)
        shutil.rmtree(source)   # only its manifest and empty folders are left
    say(f"undone; what was there is in {before}")
    return before


# ---- health ----------------------------------------------------------------

def checks(site, nightly, now=None):
    """doctor's lines about backups. `nightly`: Finding about the nightly run."""
    now = now or datetime.now(timezone.utc)
    good = [b for b in listing(site) if b["manifest"]]
    found = []
    if not good:
        found.append(Finding("warn", "no backup yet: run corner backup"))
    else:
        last = good[0]
        hours = (now - made(last)).total_seconds() / 3600
        text = f"last backup {last['name']}, {hours:.0f} h ago, {human(last['bytes'])}"
        found.append(Finding("warn", f"{text}: older than {OLD_HOURS} h, run corner backup to see why")
                     if hours > OLD_HOURS else Finding("ok", text))
        found += [Finding("warn", f"last backup: {note}") for note in last["manifest"]["notes"]]
    found.append(nightly)
    if good:
        found.append(Finding("warn", "backups are only on this machine: they undo a mistake or a bad update, "
                                     "but are lost with its disk"))
    return found


def write_status(site, nightly_on):
    """What the hub's admin page shows, next to hub.json (the only folder the hub
    can read, T-017): times and sizes, no paths and nothing from inside a backup."""
    hub = Path(site.path).parent / "hub"
    if not (hub / "hub.json").is_file():
        return   # nothing rendered yet
    good = [b for b in listing(site) if b["manifest"]]
    last = good[0] if good else None
    data = {"schema": 1, "count": len(good), "nightly": nightly_on, "elsewhere": False,
            "last": last and {"made": last["manifest"]["made"], "bytes": last["bytes"],
                              "notes": len(last["manifest"]["notes"])}}
    fd, tmp = tempfile.mkstemp(dir=hub, prefix=".backups.json.")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(data, fh)
    os.chmod(tmp, 0o644)
    os.replace(tmp, hub / "backups.json")
