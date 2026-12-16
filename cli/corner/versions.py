"""Plain dotted versions ("1.2.0") and ranges like ">=1.0 <2.0"."""
import re

_VERSION = re.compile(r"^\d+(\.\d+){0,2}$")
_COMPARATOR = re.compile(r"^(>=|<=|==|=|>|<)?(\d+(?:\.\d+){0,2})$")


def is_version(text) -> bool:
    return isinstance(text, str) and bool(_VERSION.match(text))


def parse(text):
    """'1.2' -> (1, 2, 0). Raises ValueError on anything else."""
    if not is_version(text):
        raise ValueError(f"not a version: {text!r}")
    parts = [int(p) for p in text.split(".")]
    return tuple(parts + [0] * (3 - len(parts)))


def parse_range(text):
    """'>=1.0 <2.0' -> [('>=', (1,0,0)), ('<', (2,0,0))]. Raises ValueError."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError(f"not a version range: {text!r}")
    out = []
    for token in text.split():
        m = _COMPARATOR.match(token)
        if not m:
            raise ValueError(f"not a version range: {text!r} (bad part {token!r})")
        op = m.group(1) or "=="
        out.append(("==" if op == "=" else op, parse(m.group(2))))
    return out


def satisfies(version, range_text) -> bool:
    v = parse(version)
    checks = {
        ">=": lambda a, b: a >= b, ">": lambda a, b: a > b,
        "<=": lambda a, b: a <= b, "<": lambda a, b: a < b,
        "==": lambda a, b: a == b,
    }
    return all(checks[op](v, bound) for op, bound in parse_range(range_text))
