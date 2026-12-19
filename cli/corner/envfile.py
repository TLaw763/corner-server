"""The install's .env (owner-only): secrets corner makes or is given (T-033, T-024).

Values are written single-quoted, so they are taken literally by Docker
Compose; a value can't hold a ' or a line break.
"""
import os
import secrets
import tempfile
from pathlib import Path

from .errors import CornerError
from .settings import env_name, is_secret
from .site import read_env


def env_value_ok(value):
    """Can this go in .env safely? (Written single-quoted: no ' and no line breaks.)"""
    return "'" not in value and "\n" not in value and "\r" not in value


def set_env(path, updates):
    """Set KEY='value' lines in the .env file, keeping the rest; stays owner-only."""
    path = Path(path)
    for key, value in updates.items():
        if not env_value_ok(value):
            raise CornerError(f"{key} can't contain a ' or a line break")
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    out, done = [], set()
    for line in lines:
        key = line.split("=", 1)[0].strip()
        if key in updates:
            if key not in done:
                out.append(f"{key}='{updates[key]}'")
                done.add(key)
            continue
        out.append(line)
    out += [f"{k}='{v}'" for k, v in updates.items() if k not in done]
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".env.")
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write("\n".join(out) + "\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


GENERATORS = {"token": lambda: secrets.token_hex(16)}


def fill_generated(env_file, ordered):
    """Make each missing secret whose setting says `generate` (T-024), e.g. an
    app's API key that corner hands the app on its first start. Existing values
    are never replaced. Returns the env names written."""
    have = read_env(Path(env_file))
    new = {}
    for module in ordered:
        for key, entry in module.schema.items():
            name = env_name(module.id, key)
            if is_secret(entry) and entry.get("generate") and not have.get(name):
                new[name] = GENERATORS[entry["generate"]]()
    if new:
        set_env(env_file, new)
    return sorted(new)
