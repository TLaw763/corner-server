"""Start, stop and look at an install's services (T-020).

    corner up       render, prepare folders, check ports, docker compose up, wait for health
    corner down     docker compose down (data stays)
    corner status   each service's state and health

Everything goes through Docker Compose with the rendered files, as the user
(who is in the docker group after host setup): nothing here needs root.
`runner(cmd, capture=True)` runs a command and returns (exit code, stdout);
tests pass a fake.
"""
import json
import socket
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from . import backup, kuma, nightly
from . import doctor as doc
from . import setup as setup_steps
from .errors import CornerError
from .render import address, host_facts, plan, render, render_plan

HEALTH_WAIT = 300  # seconds; Jellyfin's first start on an i3 is slow


def run(cmd, capture=True):
    """Run a command; (exit code, stdout). Output goes to the terminal when not captured."""
    try:
        done = subprocess.run(cmd, capture_output=capture, text=True)
    except FileNotFoundError:
        raise CornerError(f"'{cmd[0]}' isn't installed here: corner up needs Docker with Compose (host setup)")
    if capture and done.returncode != 0 and "permission denied" in (done.stderr or "").lower():
        raise CornerError("Docker said 'permission denied': add this user to the docker group "
                          "(host setup does), then log out and in again")
    return done.returncode, (done.stdout if capture else "")


@dataclass
class Stack:
    """The rendered files of one install, and how to call Compose on them."""
    out_dir: Path

    @property
    def base(self):
        return ["docker", "compose", "--env-file", str(self.out_dir / "corner.env"),
                "-f", str(self.out_dir / "compose.generated.yml")]

    def cmd(self, *args):
        return self.base + list(args)


def parse_ps(text):
    """`docker compose ps --format json`: a JSON list (older Compose) or one object per line."""
    text = text.strip()
    if not text:
        return []
    if text.startswith("["):
        rows = json.loads(text)
    else:
        rows = [json.loads(line) for line in text.splitlines() if line.strip()]
    return [row for row in rows if isinstance(row, dict)]   # one row per container; anything else is noise


def service_state(row):
    """'healthy', 'starting', 'running' (no healthcheck), 'unhealthy' or the container's state."""
    state = (row.get("State") or "").lower()
    health = (row.get("Health") or "").lower()
    if state != "running":
        return state or "unknown"
    return health or "running"


def published_ports(config):
    """{port: service} published on the host, from `docker compose config --format json`."""
    out = {}
    for name, service in (config.get("services") or {}).items():
        for port in service.get("ports") or []:
            published = port.get("published")
            if published not in (None, ""):
                out[int(published)] = name
    return out


def bind_sources(config):
    """Host folders the services mount (bind mounts), as Paths."""
    out = set()
    for service in (config.get("services") or {}).values():
        for volume in service.get("volumes") or []:
            if volume.get("type") == "bind" and volume.get("source"):
                out.add(Path(volume["source"]))
    return sorted(out)


def prepare_folders(sources, own_roots):
    """Create missing mount folders under the install's own folders (as this
    user, so apps can write there; Docker would create them as root). A missing
    folder anywhere else, such as the media folder, is an error to fix by hand."""
    made, missing = [], []
    roots = [Path(r).resolve() for r in own_roots]
    for src in sources:
        if src.exists():
            continue
        real = src.resolve()  # the data folder may be reached through a symlink
        if any(real == r or r in real.parents for r in roots):
            src.mkdir(parents=True, exist_ok=True)
            made.append(src)
        else:
            missing.append(src)
    if missing:
        raise CornerError([f"folder {m} doesn't exist: create it, or change the setting that points there "
                           "(media_dir is in [core])" for m in missing])
    return made


def port_in_use(port, host="127.0.0.1"):
    try:
        with socket.create_connection((host, port), timeout=0.5):
            return True
    except OSError:
        return False


def port_problems(wanted, ours, probe=port_in_use):
    """Ports this install will publish that something else already answers on."""
    return [f"port {port} (for '{service}') is already in use by another program: stop it, "
            f"or change the port in site.toml"
            for port, service in sorted(wanted.items()) if port not in ours and probe(port)]


def our_ports(rows):
    out = set()
    for row in rows:
        for pub in row.get("Publishers") or []:
            if pub.get("PublishedPort"):
                out.add(int(pub["PublishedPort"]))
    return out


def compose_json(stack, runner, *args):
    code, out = runner(stack.cmd(*args))
    if code != 0:
        raise CornerError(f"docker compose {' '.join(args)} failed (exit {code}); run it by hand to see why: "
                          + " ".join(stack.cmd(*args)))
    return out


def wait_healthy(stack, runner, services, timeout=HEALTH_WAIT, sleep=time.sleep, clock=time.monotonic):
    """Wait until every service runs and is healthy (or has no healthcheck). Returns the last rows."""
    deadline = clock() + timeout
    while True:
        rows = parse_ps(compose_json(stack, runner, "ps", "--all", "--format", "json"))
        states = {row.get("Service"): service_state(row) for row in rows}
        bad = {s: st for s, st in states.items() if st in ("unhealthy", "exited", "dead")}
        if bad:
            raise CornerError([f"service '{s}' is {st}: see `docker compose logs {s}` "
                               f"(with the same --env-file and -f as corner up)" for s, st in sorted(bad.items())])
        waiting = [s for s in services if states.get(s) not in ("healthy", "running")]
        if not waiting:
            return rows
        if clock() >= deadline:
            raise CornerError([f"service '{s}' is still {states.get(s, 'not started')} after {timeout} s"
                               for s in waiting])
        sleep(3)


def status_lines(rows):
    lines = []
    for row in sorted(rows, key=lambda r: r.get("Service", "")):
        ports = sorted({int(p["PublishedPort"]) for p in row.get("Publishers") or [] if p.get("PublishedPort")})
        lines.append(f"{row.get('Service', '?'):20} {service_state(row):10} {', '.join(map(str, ports))}")
    return lines


CORE_SERVICES = [("hub", "hub"), ("jellyfin", "Jellyfin"), ("homepage", "Homepage"), ("uptime-kuma", "Uptime Kuma")]


def addresses(config, hostname):
    """Where to open the core services, from the ports Compose will publish."""
    by_service = {service: port for port, service in published_ports(config).items()}
    return [(label, address(hostname, by_service[s])) for s, label in CORE_SERVICES if s in by_service]


def make_media_folders(ordered, values):
    """The media folders enabled modules need ([storage] media), made as this user."""
    media = doc.media_dir(values)
    made = []
    if media is None:
        return made
    folders = doc.media_folders(ordered, values)
    blocked = sorted({p for f in folders for p in doc.blockers(media, f)})
    if blocked:
        raise CornerError([f"{b} is a file or a broken link where a media folder is needed: move it away"
                           for b in blocked])
    for folder in sorted(folders):
        target = media / folder
        if not target.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            made.append(target)
    return made


def up(site, search_paths, *, pull=False, timeout=HEALTH_WAIT, runner=run, probe=port_in_use,
       say=print, sleep=time.sleep, clock=time.monotonic, usage=None, kuma_node=kuma.exec_node,
       run_steps=setup_steps.run_steps):
    """Render, check storage, prepare, start and wait. Returns the service rows."""
    _, ordered, values = render_plan(site, search_paths)
    storage = doc.storage_checks(site, ordered, values, media_tree=False, **({"usage": usage} if usage else {}))
    for finding in storage:
        if finding.level == "warn":
            say(finding.line())
    failed = [f.message for f in storage if f.level == "fail"]
    if failed:
        raise CornerError(failed)
    for folder in make_media_folders(ordered, values):
        say(f"made folder {folder}")
    stack = Stack(site.path.parent)
    config = json.loads(compose_json(stack, runner, "config", "--format", "json"))
    services = sorted((config.get("services") or {}).keys())
    if not services:
        raise CornerError("nothing to start: no module with services is on")

    for folder in prepare_folders(bind_sources(config), [site.data_dir, stack.out_dir]):
        say(f"made folder {folder}")
    running = parse_ps(compose_json(stack, runner, "ps", "--format", "json"))
    problems = port_problems(published_ports(config), our_ports(running), probe)
    if problems:
        raise CornerError(problems)
    # Files some apps must find on their first start (T-025), before anything starts.
    early = run_steps(site, ordered, say=say, before_start=True)
    failed = [r for r in early if r.state == "failed"]
    if failed:
        raise CornerError(["setup before starting didn't finish, so nothing was started:"]
                          + [f"{r.module}/{r.step}: {r.message}" for r in failed])
    # A skipped early step stops the rest of its module's steps, as within a phase.
    held = {r.module for r in early if r.state != "done"}

    args = ["up", "-d", "--remove-orphans"] + (["--pull", "always"] if pull else [])
    say("$ " + " ".join(stack.cmd(*args)))
    code, _ = runner(stack.cmd(*args), capture=False)
    if code != 0:
        raise CornerError(f"docker compose up failed (exit {code}); its output is above")
    say(f"waiting for {len(services)} services to be healthy (up to {timeout} s)…")
    rows = wait_healthy(stack, runner, services, timeout, sleep, clock)
    for line in status_lines(rows):
        say(line)
    for name, url in addresses(config, host_facts()["hostname"]):
        say(f"{name:12} {url}")
    if kuma.SERVICE in services:
        kuma.ensure(site, stack, say=say, run_node=kuma_node)   # T-033: no setup screens
    wanted = values.get("core", {}).get("backup_nightly", False)
    nightly.apply(site, wanted, runner, say=say)
    backup.write_status(site, wanted and nightly.is_on(site))
    # Modules' own setup steps (T-024), now that their apps answer.
    for mid in sorted(held):
        say(f"setup {mid}: its other steps wait: a step before start didn't finish")
    failed = [r for r in run_steps(site, [m for m in ordered if m.id not in held], say=say) if r.state == "failed"]
    if failed:
        raise CornerError(["the services are up, but setup didn't finish:"]
                          + [f"{r.module}/{r.step}: {r.message}" for r in failed]
                          + ["fix that, then run corner up again (finished steps are skipped)"])
    return rows


def doctor(site, search_paths, *, runner=run, probe=port_in_use, say=print, usage=None):
    """Check the install without changing anything. Returns 'ok', 'warn' or 'fail'.
    Every check runs and prints its line, even when Docker is down."""
    # Plugins' compose checks need Docker: they run below, as their own check.
    ordered, values = plan(site, search_paths, check_plugins=False)
    findings = doc.storage_checks(site, ordered, values, **({"usage": usage} if usage else {}))
    docker_ok, detail = doc.docker_reachable(runner)
    findings += doc.docker_checks(runner, reachable=(docker_ok, detail))
    if docker_ok:
        plugins_dir = (site.data_dir / "modules").resolve()
        if any(m.path.parent == plugins_dir for m in ordered):
            try:
                plan(site, search_paths)
                findings.append(doc.Finding("ok", "installed plugins pass their checks"))
            except CornerError as exc:
                findings += [doc.Finding("fail", line) for line in exc.problems]
        ours = set()
        stack = Stack(site.path.parent)
        if (stack.out_dir / "compose.generated.yml").is_file():
            code, out = runner(stack.cmd("ps", "--format", "json"))
            if code == 0:
                ours = our_ports(parse_ps(out))
        findings += doc.port_checks(ordered, values, ours, probe)
    else:
        findings.append(doc.Finding("warn", "ports and plugins not checked: they need Docker"))
    if "core" in values:
        findings += backup.checks(site, nightly.check(site, values["core"]["backup_nightly"], runner))
    for finding in findings:
        say(finding.line())
    result = doc.worst(findings)
    say({"ok": "all good", "warn": "works, with warnings above",
         "fail": "fix the FAIL lines above, then run corner doctor again"}[result])
    return result


def down(site, runner=run, say=print):
    stack = Stack(site.path.parent)
    if not (stack.out_dir / "compose.generated.yml").is_file():
        raise CornerError(f"nothing rendered in {stack.out_dir}: run corner up first")
    # --remove-orphans: containers of a module turned off since the last up are gone too.
    args = ["down", "--remove-orphans"]
    say("$ " + " ".join(stack.cmd(*args)))
    code, _ = runner(stack.cmd(*args), capture=False)
    if code != 0:
        raise CornerError(f"docker compose down failed (exit {code})")


def status(site, runner=run, say=print):
    """Print each service; returns True when all run and none is unhealthy."""
    stack = Stack(site.path.parent)
    if not (stack.out_dir / "compose.generated.yml").is_file():
        raise CornerError(f"nothing rendered in {stack.out_dir}: run corner up first")
    rows = parse_ps(compose_json(stack, runner, "ps", "--all", "--format", "json"))
    if not rows:
        say("nothing running")
        return False
    for line in status_lines(rows):
        say(line)
    return all(service_state(r) in ("healthy", "running") for r in rows)
