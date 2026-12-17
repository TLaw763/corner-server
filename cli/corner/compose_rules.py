"""What an installed (service) module's compose file may do (D-019, T-015).

A module installed at runtime is code the owner didn't review line by line, so
its containers get no more than an ordinary app needs: no privileges, no host
network, no Docker socket, no other module's settings or secrets, and files
only from its own folder (read-only) and its own data folder.

The rules read Compose's own view of the file (`docker compose config --format
json`), so the CLI needs no YAML parser (D-001). `check_compose` is pure and
unit-tested on JSON; `compose_config` runs Docker.
"""
import json
import os
import re
import subprocess

from .errors import CornerError
from .modules import port_numbers, service_host
from .settings import env_key, env_name, is_secret

# Service keys a plugin may use. Anything else (privileged, cap_add, devices,
# network_mode, pid, ipc, userns_mode, security_opt, container_name, build,
# volumes_from, sysctls, runtime, cgroup_parent, deploy (can hand out GPUs),
# secrets, configs, …) is refused.
SERVICE_KEYS = {
    "image", "profiles", "restart", "environment", "ports", "expose",
    "volumes", "networks", "command", "entrypoint", "working_dir", "user",
    "healthcheck", "labels", "depends_on", "read_only", "tmpfs", "init", "tty",
    "stdin_open", "stop_grace_period", "stop_signal", "logging", "mem_limit",
    "mem_reservation", "cpus", "cpu_shares", "shm_size", "hostname",
    "pull_policy", "platform", "extra_hosts", "dns", "annotations", "attach",
    "scale", "ulimits",
}
TOP_KEYS = {"name", "services", "volumes", "networks"}
VOLUME_KEYS = {"name", "labels"}
SITE_VARS = {"CORNER_DATA", "CORNER_SITE_NAME", "CORNER_CORE_VERSION"}
_VAR = re.compile(r"\$\{?([A-Za-z_][A-Za-z0-9_]*)")


def referenced_vars(text):
    """Variables a string interpolates; `$$` is a literal $ and doesn't count."""
    return set(_VAR.findall(text.replace("$$", "")))


def _strings(value):
    """Every key and string value in a parsed compose file."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield str(key)
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


def check_raw(module, raw):
    """Checks on Compose's view of the file *before* interpolation (`config
    --no-interpolate --no-normalize`): YAML is parsed (flow style, quoting and
    escapes can't hide anything), `include` and `extends` are merged in, and
    `${…}` and `env_file` are still as written. Returns problems.
    """
    out = []
    own = f"CORNER_{env_key(module.id)}__"
    found = set()
    for text in _strings(raw):
        found |= referenced_vars(text)
    for var in sorted(found):
        if var not in SITE_VARS and not var.startswith(own):
            out.append(f"uses ${{{var}}}: a plugin may only read its own settings ({own}…) and "
                       f"{', '.join(sorted(SITE_VARS))}; write $$ for a literal $")
    for name, svc in sorted((raw.get("services") or {}).items()):
        where = f"service '{name}'"
        if svc.get("env_file"):
            out.append(f"{where}: uses 'env_file': a plugin gets its settings through ${{CORNER_…}} variables instead")
        env = svc.get("environment") or {}
        bare = ([k for k, v in env.items() if v is None] if isinstance(env, dict)
                else [e for e in env if isinstance(e, str) and "=" not in e])
        for key in sorted(bare):
            out.append(f"{where}: environment '{key}' has no value, so Docker would copy it from the "
                       "server's environment; give it a value")
    return out


def _inside(path, folder):
    path, folder = os.path.normpath(path), os.path.normpath(folder)
    return path == folder or path.startswith(folder + os.sep)


def check_compose(module, config, *, data_dir, project, allowed_ports):
    """Check Compose's JSON view of a plugin's compose file. Pure. Returns problems.

    - every service: an image, no build, profiles = [module id], only SERVICE_KEYS;
    - bind mounts: read-only from the module folder, or exactly <data_dir>/<id>
      (writable). Not a subfolder of it: the container could swap one for a
      symlink to anywhere on the host;
    - named volumes and networks: the module's own only (no external, no driver);
    - published ports: only the ones [compose] ports declares;
    - no env_file (refused in check_raw too: Compose inlines it, so the JSON
      view only shows the values it read, from wherever it read them);
    - the [hub] url names one of its services.
    """
    out = []
    module_dir = str(module.path)
    own_data = os.path.join(str(data_dir), module.id)
    for key in sorted(set(config) - TOP_KEYS):
        out.append(f"top-level '{key}' isn't allowed for a plugin")

    volumes = config.get("volumes") or {}
    for name, spec in sorted(volumes.items()):
        spec = spec or {}
        for key in sorted(set(spec) - VOLUME_KEYS):
            out.append(f"volume '{name}': '{key}' isn't allowed (only plain named volumes)")
        if spec.get("name") not in (None, f"{project}_{name}"):
            out.append(f"volume '{name}': a custom 'name' could reach another app's data")

    networks = config.get("networks") or {}
    for name, spec in sorted(networks.items()):
        if name != "default":
            out.append(f"network '{name}': plugins use only the default network")
        elif (spec or {}).get("external") or (spec or {}).get("driver") or \
                (spec or {}).get("name") not in (None, f"{project}_default"):
            out.append("network 'default' must not be changed")

    services = config.get("services") or {}
    if not services:
        out.append("has no services")
    for name, svc in sorted(services.items()):
        where = f"service '{name}'"
        for key in sorted(k for k, v in svc.items() if k not in SERVICE_KEYS and v not in (None, "", [], {}, False)):
            out.append(f"{where}: '{key}' isn't allowed for a plugin")
        if not svc.get("image"):
            out.append(f"{where}: needs a prebuilt 'image'")
        if svc.get("profiles") != [module.id]:
            out.append(f"{where}: must have profiles: [\"{module.id}\"]")
        for net, attach in (svc.get("networks") or {}).items():
            if net != "default":
                out.append(f"{where}: may only join the default network")
            elif attach:
                # aliases or fixed addresses could take another service's name on the shared network
                out.append(f"{where}: network settings ({', '.join(sorted(attach))}) aren't allowed for a plugin")
        env = svc.get("environment") or {}
        if isinstance(env, dict):
            for key in sorted(k for k, v in env.items() if v is None):
                out.append(f"{where}: environment '{key}' has no value; give it one")

        for vol in svc.get("volumes") or []:
            kind, source = vol.get("type"), vol.get("source") or ""
            target = vol.get("target", "?")
            if kind == "volume":
                if source and source not in volumes:
                    out.append(f"{where}: volume '{source}' isn't one of its own")
            elif kind == "tmpfs":
                pass
            elif kind == "bind":
                if "docker.sock" in source:
                    out.append(f"{where}: the Docker socket can't be mounted (it gives full control of the server)")
                elif _inside(source, module_dir):
                    if not vol.get("read_only"):
                        out.append(f"{where}: '{target}' from the module folder must be read-only (add :ro)")
                elif os.path.normpath(source) == os.path.normpath(own_data):
                    pass
                elif _inside(source, own_data):
                    out.append(f"{where}: mount the whole data folder ${{CORNER_DATA}}/{module.id}, "
                               f"not a folder inside it ({source})")
                else:
                    out.append(f"{where}: '{source}' is outside the module's folder and its data "
                               f"folder ${{CORNER_DATA}}/{module.id}")
            else:
                out.append(f"{where}: mount type '{kind}' isn't allowed")

        for port in svc.get("ports") or []:
            published = port.get("published")
            if published in (None, ""):
                continue
            try:
                number = int(str(published))
            except ValueError:
                out.append(f"{where}: published port range '{published}' isn't allowed")
                continue
            if number not in allowed_ports:
                out.append(f"{where}: publishes port {number}, which [compose] ports doesn't declare")

    host = service_host(module)
    if host is not None and host not in services:
        out.append(f"[hub] url names '{host}', which isn't one of its services ({', '.join(sorted(services))})")
    return out


_PLACEHOLDER = {"port": 1, "int": 1, "bool": False}


def check_values(module, answers):
    """Setting values to check the compose file with: the site's answers, else
    defaults, else a harmless placeholder. Secrets are never read."""
    values = {}
    for key, entry in module.schema.items():
        if is_secret(entry):
            continue
        if key in answers:
            values[key] = answers[key]
        elif "default" in entry:
            values[key] = entry["default"]
        else:
            values[key] = _PLACEHOLDER.get(entry.get("type"), "x")
    return values


def _env_text(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (list, dict)):
        return json.dumps(value, separators=(",", ":"), sort_keys=True)
    return str(value)


def compose_config(module, *, data_dir, site_name, values, project, raw=False, docker="docker"):
    """Run `docker compose config` on the module's file alone. Returns parsed JSON.

    raw=True: the view before interpolation and normalisation (see check_raw).

    The environment is built from scratch (not the caller's), so the result
    doesn't depend on who runs it, and only the module's own settings exist.
    """
    env = {k: os.environ[k] for k in ("PATH", "HOME", "DOCKER_HOST", "DOCKER_CONFIG", "XDG_RUNTIME_DIR")
           if k in os.environ}
    env.update({
        "COMPOSE_PROFILES": module.id,
        "CORNER_DATA": str(data_dir),
        "CORNER_SITE_NAME": site_name,
        "CORNER_CORE_VERSION": "0.0.0",
    })
    for key, value in values.items():
        env[env_name(module.id, key)] = _env_text(value)
    for key, entry in module.schema.items():
        if is_secret(entry):
            env[env_name(module.id, key)] = "secret-placeholder"
    cmd = [docker, "compose", "--project-name", project, "--project-directory", str(module.path),
           "-f", str(module.compose_file), "config", "--format", "json"]
    if raw:
        cmd[-2:-2] = ["--no-interpolate", "--no-normalize"]  # after "config"
    try:
        result = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=60)
    except FileNotFoundError:
        raise CornerError("Docker isn't installed here: checking a plugin needs `docker compose` "
                          "(run this on the server)")
    except subprocess.TimeoutExpired:
        raise CornerError("`docker compose config` took over 60 s")
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip().splitlines()
        raise CornerError([f"{module.compose_file}: Docker Compose refused it: {line}" for line in detail[-5:]]
                          or f"{module.compose_file}: Docker Compose refused it")
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        raise CornerError("`docker compose config` didn't return JSON; Docker Compose 2.20 or newer is needed")


def check_plugin(module, *, data_dir, site_name, answers, loader=None):
    """Every compose check for an installed module. Raises CornerError listing
    all problems; returns Compose's (normalised) view of its file.

    `loader` runs Docker (default compose_config); tests pass a fake.
    """
    loader = loader or compose_config
    where = f"module '{module.id}'"
    if module.compose_file is None:
        raise CornerError(f"{where}: a plugin needs a [compose] file")
    values = check_values(module, answers)
    project = f"corner-check-{module.id}"
    kw = dict(data_dir=data_dir, site_name=site_name, values=values, project=project)
    problems = [f"{where}: {line}" for line in check_raw(module, loader(module, raw=True, **kw))]
    if problems:
        # Stop here: the normalised view would read env files and fill in values.
        raise CornerError(problems)
    config = loader(module, **kw)
    allowed = set(port_numbers(module, values))
    problems += [f"{where}: {line}" for line in
                 check_compose(module, config, data_dir=data_dir, project=project, allowed_ports=allowed)]
    if problems:
        raise CornerError(problems)
    return config


def names_in_use(modules, *, data_dir, site_name, loader=None):
    """Service and volume names other modules' compose files use: they share one
    compose project with a plugin (compose.generated.yml includes them all).
    Modules whose file Compose can't read are skipped (they are checked elsewhere)."""
    loader = loader or compose_config
    services, volumes = {}, {}
    for module in modules:
        if module.compose_file is None:
            continue
        values = check_values(module, {})
        try:
            config = loader(module, data_dir=data_dir, site_name=site_name, values=values,
                            project=f"corner-check-{module.id}")
        except CornerError:
            continue
        for name in config.get("services") or {}:
            services.setdefault(name, module.id)
        for name in config.get("volumes") or {}:
            volumes.setdefault(name, module.id)
    return services, volumes
