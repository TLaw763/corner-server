"""The nightly backup's timer (T-042): a systemd *user* timer, so nothing here
needs root. The user's services only run while nobody is logged in if lingering
is on; that is one sudo command, run once by the owner (D-022, R-006). Host
setup does it on new installs.

`corner up` turns the timer on and off, following [core] backup_nightly.
"""
import getpass
import os
from pathlib import Path

from . import REPO_ROOT
from .doctor import Finding
from .errors import CornerError

LINGER = Path("/var/lib/systemd/linger")   # one empty file per user with lingering on
AT = "04:15"                               # after midnight's downloads, before anyone is up


def user_units():
    return Path.home() / ".config" / "systemd" / "user"


def unit_name(site):
    return "corner-backup" if site.compose_project == "corner" else f"corner-backup-{site.compose_project}"


def linger_command():
    return f"sudo loginctl enable-linger {getpass.getuser()}"


def lingering():
    return (LINGER / getpass.getuser()).exists()


def _quote(arg):
    """One word of ExecStart=: quoted, and systemd's own % and $ taken literally."""
    text = str(arg).replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%").replace("$", "$$")
    return f'"{text}"'


def unit_files(site):
    name = unit_name(site)
    command = " ".join(_quote(a) for a in (REPO_ROOT / "cli" / "bin" / "corner", "backup", "--nightly", "--site", site.path))
    head = "# Written by corner up (T-042). Do not edit: changes are overwritten.\n"
    return {
        f"{name}.service": head + f"""[Unit]
Description=corner: nightly backup of settings and app databases

[Service]
Type=oneshot
ExecStart={command}
Nice=15
IOSchedulingClass=idle
TimeoutStartSec=3h
""",
        # Persistent: a night the server was off is caught up when it starts.
        f"{name}.timer": head + f"""[Unit]
Description=corner: nightly backup, at {AT}

[Timer]
OnCalendar=*-*-* {AT}:00
Persistent=true

[Install]
WantedBy=timers.target
""",
    }


def _systemctl(runner, *args):
    """(exit code, output) of systemctl --user; over ssh the variable it needs may be missing."""
    return runner(["env", f"XDG_RUNTIME_DIR=/run/user/{os.getuid()}", "systemctl", "--user", *args])


def _remove(runner, folder, name):
    _systemctl(runner, "disable", "--now", f"{name}.timer")
    for end in (".service", ".timer"):
        (folder / f"{name}{end}").unlink(missing_ok=True)
    _systemctl(runner, "daemon-reload")


def _old_names(site, folder):
    """Timers for this same site.toml under another name: compose_project was changed."""
    ours = f'"--site" {_quote(site.path)}'
    return [f.stem for f in sorted(folder.glob("corner-backup*.service"))
            if f.stem != unit_name(site) and ours in f.read_text(encoding="utf-8")]


def is_on(site):
    return (user_units() / f"{unit_name(site)}.timer").is_file()


def apply(site, wanted, runner, say=print):
    """Make the timer match the setting. Never stops corner up: a problem is a
    warning, and doctor keeps saying it."""
    try:
        _apply(site, wanted, runner, say)
    except (CornerError, OSError) as exc:
        say(f"warn: couldn't turn the nightly backup {'on' if wanted else 'off'}: {exc}")


def _apply(site, wanted, runner, say):
    timer = f"{unit_name(site)}.timer"
    folder, files = user_units(), unit_files(site)

    for name in _old_names(site, folder):
        _remove(runner, folder, name)
    if not wanted:
        if is_on(site):
            _remove(runner, folder, unit_name(site))
            say("nightly backup turned off ([core] backup_nightly)")
        return
    if not lingering():
        say(f"warn: the nightly backup isn't on yet: the owner runs once `{linger_command()}`, then corner up again")
        return
    same = all((folder / n).is_file() and (folder / n).read_text(encoding="utf-8") == text for n, text in files.items())
    if same and _systemctl(runner, "is-active", timer)[0] == 0:
        return
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (folder / name).write_text(text, encoding="utf-8")
    if _systemctl(runner, "daemon-reload")[0] == 0 and _systemctl(runner, "enable", "--now", timer)[0] == 0:
        say(f"nightly backup on, every night at {AT}")
        return
    _remove(runner, folder, unit_name(site))   # no leftover that looks like it's on
    say("warn: couldn't turn on the nightly backup: is `systemctl --user status` working for this user?")


def check(site, wanted, runner):
    """doctor's line about the nightly run."""
    if not wanted:
        return Finding("ok", "nightly backup is off ([core] backup_nightly = false)")
    if not lingering():
        return Finding("warn", f"nightly backup isn't on: the owner runs once `{linger_command()}`, then corner up")
    name = unit_name(site)
    try:
        if not is_on(site) or _systemctl(runner, "is-active", f"{name}.timer")[0] != 0:
            return Finding("warn", "nightly backup isn't on: run corner up")
        if _systemctl(runner, "is-failed", f"{name}.service")[0] == 0:
            return Finding("warn", f"the last nightly backup failed: `journalctl --user -u {name}` says why")
    except CornerError as exc:
        return Finding("warn", f"nightly backup not checked: {exc}")
    return Finding("ok", f"nightly backup is on, at {AT}")
