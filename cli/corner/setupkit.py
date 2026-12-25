"""Helpers for modules' setup steps (T-024): `from corner import setupkit as kit`.

Python stdlib only, like the rest of corner. A step reads its settings from
the environment corner gives it (see setup.py), talks to apps over their
published ports on this machine, prints one line per change, and ends with
kit.done(), kit.skip() or kit.fail().
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .settings import env_name


def setting(key, module=None):
    """A setting of this module (or another), from corner.env or .env; None if unset."""
    value = os.environ.get(env_name(module or os.environ["CORNER_MODULE"], key))
    return value if value not in (None, "") else None


def local_url(port):
    """An app on this machine, by its published port."""
    return f"http://127.0.0.1:{int(port)}"


class HttpError(Exception):
    def __init__(self, status, message):
        super().__init__(f"HTTP {status}: {message}")
        self.status = status


def plain(message, limit=240):
    """One readable line from an app's answer (often JSON over several lines)."""
    text = str(message)
    try:   # *arr validation errors: a list of {errorMessage}
        found = [e.get("errorMessage") for e in json.loads(text[text.index("["):]) if isinstance(e, dict)]
        if any(found):
            text = text[:text.index("[")] + "; ".join(m for m in found if m)
    except (ValueError, TypeError, AttributeError):
        pass
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit - 1] + "…"


def _one_line_errors(kind, err, tb):
    """An app or network error ends the step with one line corner can report,
    not a traceback; anything else is a bug in the step and keeps its traceback."""
    if issubclass(kind, (HttpError, OSError)):
        say(f"failed: {plain(err)}")
        sys.exit(1)
    sys.__excepthook__(kind, err, tb)


# Only in a step's own process (corner sets CORNER_STEP for it): the corner
# CLI imports this module too, and its own errors keep their tracebacks.
if os.environ.get("CORNER_STEP"):
    sys.excepthook = _one_line_errors


def request(method, url, body=None, headers=None, timeout=30):
    """JSON in, JSON out (None for an empty answer). Raises HttpError or OSError."""
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, method=method, headers=dict(headers or {}))
    if data is not None:
        req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            raw = res.read()
    except urllib.error.HTTPError as err:
        with err:
            text = err.read(64_000).decode("utf-8", "replace")   # whole, so plain() can parse it
        raise HttpError(err.code, text.strip() or err.reason) from None
    return json.loads(raw) if raw.strip() else None


def wait_until(check, what, timeout=120, every=2, clock=time.monotonic, sleep=time.sleep):
    """Call check() until it returns something truthy; fail() if it never does."""
    end = clock() + timeout
    last = None
    while True:
        try:
            result = check()
            if result:
                return result
        except HttpError as err:
            if err.status in (401, 403):   # it answers, and refuses: waiting won't help
                fail(f"{what} refused corner's API key ({err.status}): "
                     "restarting the app puts corner's key back (corner sets it at every start)")
            last = err
        except (OSError, ValueError) as err:
            last = err
        if clock() >= end:
            fail(f"{what} didn't answer within {timeout} s" + (f" ({last})" if last else ""))
        sleep(every)


def jellyfin():
    """(base URL, API key) of the core's Jellyfin; skip() if corner has no key yet (D-024)."""
    key = setting("jellyfin_api_key", "core")
    if not key:
        skip("needs a Jellyfin API key: run once `corner logins set jellyfin`, then `corner up`")
    base = local_url(setting("jellyfin_port", "core") or 8096)

    def answers():
        try:
            request("GET", f"{base}/System/Info", headers=jellyfin_headers(key))
        except HttpError as err:
            if err.status not in (401, 403):
                raise
        return True   # a refused key is for the step's own call to report

    # Docker can call Jellyfin healthy while it is still loading and answers 503.
    wait_until(answers, "Jellyfin")
    return base, key


def jellyfin_headers(key):
    return {"Authorization": f'MediaBrowser Token="{key}"'}


def open_at_home(config_xml):
    """Before Sonarr, Radarr or Prowlarr starts: no login asked from the home
    network, unless its config.xml already says otherwise (T-046). On its own
    such an app asks everyone for a login nobody has made. From then on the
    hub's admin page changes it, and this leaves it alone. True if written."""
    path = Path(config_xml)
    line = "  <AuthenticationRequired>DisabledForLocalAddresses</AuthenticationRequired>\n"
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    if "<AuthenticationRequired>" in text:
        return False
    if not text.strip():
        text = "<Config>\n</Config>\n"
    head, end, tail = text.rpartition("</Config>")
    if not end:
        fail(f"{path} isn't a settings file corner can read")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".corner-tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)   # it holds the app's API key
    with os.fdopen(fd, "w", encoding="utf-8") as out:
        out.write(head + ("" if head.endswith("\n") else "\n") + line + end + tail)
    os.chmod(tmp, path.stat().st_mode & 0o777 if path.is_file() else 0o600)
    tmp.replace(path)
    return True


def say(line):
    print(line, flush=True)


def done(message="done"):
    say(message)
    sys.exit(0)


def skip(message):
    say(message)
    sys.exit(2)


def fail(message):
    say(message)
    sys.exit(1)
