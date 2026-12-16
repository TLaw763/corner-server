"""corner: renders and manages a corner-server install (D-001, ADR-0003).

Python 3.11+ standard library only. Pure functions (parse, validate, resolve,
render) live apart from the code that writes files or runs commands, so they
can be unit-tested against sample sites.
"""
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def core_version() -> str:
    """The core version this checkout carries (the repo's VERSION file)."""
    return (REPO_ROOT / "VERSION").read_text(encoding="utf-8").strip()
