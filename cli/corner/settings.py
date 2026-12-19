"""Settings schema (ADR-0003 §2): check the schema itself, then check answers against it."""
import ipaddress
import re

TYPES = ("string", "int", "bool", "enum", "list", "map", "path", "drive", "host", "port", "secret")
_ENTRY_KEYS = {"key", "type", "label", "help", "default", "required", "validate",
               "step", "when", "scope", "advanced", "generate"}
# `generate` on a secret: corner makes the value once and keeps it in .env (T-024).
GENERATE_KINDS = ("token",)
_VALIDATE_KEYS = {"min", "max", "pattern", "choices"}
SETTING_KEY = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z0-9_]+)*$")
_HOSTNAME = re.compile(r"^(?=.{1,253}$)([A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?)(\.[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*$")


def is_secret(entry) -> bool:
    return entry.get("type") == "secret" or entry.get("scope") == "secret"


def check_schema(entries, where, problems):
    """Check a module's [[settings]] list. Adds to `problems`; returns nothing."""
    keys, env_parts = set(), {}
    for i, entry in enumerate(entries, 1):
        if not isinstance(entry, dict):
            problems.add(where, f"setting {i} must be a table")
            continue
        before = len(problems.items)
        key = entry.get("key")
        sw = f"{where} setting '{key}'" if isinstance(key, str) else f"{where} setting {i}"
        if not isinstance(key, str) or not SETTING_KEY.match(key):
            problems.add(sw, "'key' must be lowercase words joined by dots, e.g. 'tv.host'")
        elif key in keys:
            problems.add(sw, "duplicate key")
        elif key == "enabled":
            problems.add(sw, "'enabled' is reserved (it turns the module on or off in site.toml)")
        elif env_key(key) in env_parts:
            problems.add(sw, f"clashes with '{env_parts[env_key(key)]}': both become the same "
                             f"environment variable (…__{env_key(key)})")
        else:
            keys.add(key)
            env_parts[env_key(key)] = key
        for extra in sorted(set(entry) - _ENTRY_KEYS):
            problems.add(sw, f"unknown field '{extra}'")
        kind = entry.get("type")
        if kind not in TYPES:
            problems.add(sw, f"'type' must be one of {', '.join(TYPES)}")
            continue
        if not isinstance(entry.get("label"), str) or not entry["label"].strip():
            problems.add(sw, "'label' is required (the question shown to the user)")
        for flag in ("required", "advanced"):
            if flag in entry and not isinstance(entry[flag], bool):
                problems.add(sw, f"'{flag}' must be true or false")
        if entry.get("scope", "site") not in ("site", "secret"):
            problems.add(sw, "'scope' must be 'site' or 'secret'")
        rules = entry.get("validate", {})
        if not isinstance(rules, dict):
            problems.add(sw, "'validate' must be a table")
            rules = {}
        for extra in sorted(set(rules) - _VALIDATE_KEYS):
            problems.add(sw, f"unknown validate rule '{extra}'")
        for bound in ("min", "max"):
            if bound in rules and (isinstance(rules[bound], bool) or not isinstance(rules[bound], (int, float))):
                problems.add(sw, f"validate '{bound}' must be a number")
        if "pattern" in rules:
            try:
                re.compile(rules["pattern"])
            except (re.error, TypeError):
                problems.add(sw, "validate 'pattern' is not a valid regular expression")
        if "choices" in rules or kind == "enum":
            choices = rules.get("choices")
            if not isinstance(choices, list) or not choices or not all(isinstance(c, str) for c in choices):
                problems.add(sw, "validate 'choices' must be a list of words (an enum needs one)")
        when = entry.get("when", {})
        if not isinstance(when, dict):
            problems.add(sw, "'when' must be a table like { \"other.key\" = \"value\" }")
        if "generate" in entry:
            if not is_secret(entry):
                problems.add(sw, "'generate' is only for secrets")
            elif entry["generate"] not in GENERATE_KINDS:
                problems.add(sw, f"'generate' must be one of {', '.join(GENERATE_KINDS)}")
        if "default" in entry:
            if is_secret(entry):
                problems.add(sw, "a secret can't have a default")
            elif len(problems.items) == before:
                # Only check the default against a schema entry that is itself sound.
                error = value_error(entry, entry["default"])
                if error:
                    problems.add(sw, f"default {error}")
    # `when` may only point at keys of the same module.
    for entry in entries:
        if isinstance(entry, dict) and isinstance(entry.get("when"), dict):
            for other in entry["when"]:
                if other not in keys:
                    problems.add(f"{where} setting '{entry.get('key')}'",
                                 f"'when' names unknown setting '{other}'")


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def value_error(entry, value):
    """Why `value` is wrong for this schema entry, or None if it is fine."""
    kind = entry["type"]
    rules = entry.get("validate", {}) or {}
    if kind in ("string", "secret", "path", "drive", "host", "enum"):
        if not isinstance(value, str):
            return "must be text"
        if kind in ("path", "drive") and not value.startswith("/"):
            return "must be a full path starting with /"
        if kind == "host" and not _is_host(value):
            return f"'{value}' is not an address or host name"
        if kind == "enum" and value not in rules.get("choices", []):
            return f"must be one of {', '.join(rules.get('choices', []))}"
        size = len(value)
    elif kind in ("int", "port"):
        if not _is_int(value):
            return "must be a whole number"
        if kind == "port" and not 1 <= value <= 65535:
            return "must be a port between 1 and 65535"
        size = value
    elif kind == "bool":
        return None if isinstance(value, bool) else "must be true or false"
    elif kind == "list":
        if not isinstance(value, list):
            return "must be a list"
        size = len(value)
    elif kind == "map":
        if not isinstance(value, dict):
            return "must be a table"
        size = len(value)
    else:  # unreachable once check_schema passed
        return f"has unknown type '{kind}'"
    if "min" in rules and size < rules["min"]:
        return f"is below the minimum ({rules['min']})"
    if "max" in rules and size > rules["max"]:
        return f"is above the maximum ({rules['max']})"
    if "pattern" in rules and isinstance(value, str) and not re.fullmatch(rules["pattern"], value):
        return "doesn't match the expected format"
    return None


def _is_host(text):
    try:
        ipaddress.ip_address(text)
        return True
    except ValueError:
        return bool(_HOSTNAME.match(text))


def flatten(table, schema, prefix=""):
    """site.toml answers -> {dotted key: value}.

    TOML turns `tv.host = "x"` into nested tables, so walk them back into
    dotted keys, but stop at a key the schema declares (a `map` setting's
    value is itself a table).
    """
    out = {}
    for name, value in table.items():
        key = f"{prefix}{name}"
        if isinstance(value, dict) and key not in schema:
            out.update(flatten(value, schema, key + "."))
        else:
            out[key] = value
    return out


def resolve_values(module, answers, secrets, where, problems):
    """Check one module's answers; return {key: value} with defaults filled in.

    `answers` come from site.toml, `secrets` (env var name -> value) from the
    install's .env. Secret values are only checked for presence and format;
    they are never returned, so they can't reach hub.json or the env file.
    """
    schema = module.schema
    values = {}
    for key in sorted(set(answers) - set(schema)):
        problems.add(where, f"unknown setting '{key}' (module {module.id} has no such question)")
    for key, entry in schema.items():
        if is_secret(entry) and key in answers:
            problems.add(where, f"'{key}' is a secret: put it in .env as {env_name(module.id, key)}, not in site.toml")
    # Defaults first, so `when` can look at them.
    for key, entry in schema.items():
        if is_secret(entry):
            continue
        if key in answers:
            values[key] = answers[key]
        elif "default" in entry:
            values[key] = entry["default"]
    # A setting whose `when` fails is dropped, which can make another setting's
    # `when` fail in turn: repeat until nothing changes, so declaration order
    # never matters.
    active = set(schema)
    changed = True
    while changed:
        changed = False
        for key in sorted(active):
            if not _applies(schema[key], values):
                active.discard(key)
                values.pop(key, None)
                changed = True
    for key, entry in schema.items():
        if key not in active:
            continue
        if is_secret(entry):
            name = env_name(module.id, key)
            if name in secrets:
                # .env holds text only, so check text-typed secrets fully and the rest for presence.
                textual = entry["type"] in ("string", "secret", "path", "drive", "host", "enum")
                error = value_error(entry, secrets[name]) if textual else None
                if error:
                    problems.add(where, f"secret {name} in .env {error}")
            elif entry.get("required") and not entry.get("generate"):
                # A generated secret is made by render, right after these checks.
                problems.add(where, f"'{entry['label']}' is required: set {name} in .env")
            continue
        if key not in values:
            if entry.get("required"):
                problems.add(where, f"'{key}' ({entry['label']}) is required")
            continue
        error = value_error(entry, values[key])
        if error:
            problems.add(where, f"'{key}' {error}")
    return values


def _applies(entry, values):
    return all(values.get(other) == wanted for other, wanted in (entry.get("when") or {}).items())


def env_name(module_id, key):
    """Environment variable for a setting: CORNER_<MODULE>__<KEY>, e.g.
    tv-samsung + tv.host -> CORNER_TV_SAMSUNG__TV_HOST."""
    return f"CORNER_{env_key(module_id)}__{env_key(key)}"


def env_key(text):
    return re.sub(r"[^A-Z0-9]", "_", text.upper())
