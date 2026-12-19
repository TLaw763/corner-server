"""Run modules' [[setup]] steps (ADR-0003 §2, T-024).

`corner up` runs them once the services are healthy, module by module in
dependency order, each module's steps in the order module.toml lists them.
A step is a Python script in the module folder, run on the server as the
install's user, never as root (D-022). Steps must be idempotent: corner runs
them on every `corner up`, and a step that finds its work done says so and
exits 0.

What a step gets (environment): everything in corner.env (non-secret
settings), its own module's secrets from the install's .env
(CORNER_<MODULE>__*), the Jellyfin API key corner keeps for the media
modules (D-024) and nothing else from .env (no other module's secrets, no
Kuma login); CORNER_MODULE and CORNER_STEP; and PYTHONPATH so it can
`from corner import setupkit`. An `interactive` step runs attached to the
terminal so it can ask; others are captured and summarised. Its exit code:
0 done, 2 skipped (it printed what the owner has to do first), anything
else failed. A failed or skipped step stops the rest of that module's
steps; other modules carry on.
"""
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from . import REPO_ROOT
from .settings import env_key, env_name
from .site import read_env

SKIPPED = 2
STEP_TIMEOUT = 300


@dataclass
class StepResult:
    module: str
    step: str
    state: str      # "done", "skipped" or "failed"
    message: str    # the step's last line, or why corner didn't run it


# Shared secrets every step may read, besides its own module's (D-024).
SHARED_SECRETS = (env_name("core", "jellyfin_api_key"),)


def step_env(site, module, step):
    env = dict(os.environ)
    env.update(read_env(site.path.parent / "corner.env"))
    own = f"CORNER_{env_key(module.id)}__"
    env.update({k: v for k, v in read_env(site.data_dir / ".env").items()
                if k.startswith(own) or k in SHARED_SECRETS})
    env["CORNER_MODULE"] = module.id
    env["CORNER_STEP"] = step["id"]
    env["PYTHONPATH"] = str(REPO_ROOT / "cli")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def run_script(cmd, env, cwd, timeout, interactive=False):
    """Run one step: (exit code, output lines). Output keeps stdout and stderr
    in the order they were printed. An interactive step talks to the terminal
    directly (no timeout: it waits for the person), so it has no lines here."""
    try:
        if interactive:
            return subprocess.run(cmd, env=env, cwd=cwd).returncode, []
        done = subprocess.run(cmd, env=env, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              stdin=subprocess.DEVNULL, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 1, [f"didn't finish within {timeout} s"]
    return done.returncode, [line for line in done.stdout.splitlines() if line.strip()]


def run_steps(site, ordered, *, say=print, run=run_script, timeout=STEP_TIMEOUT, has_terminal=sys.stdin.isatty):
    """Run every module's steps. Returns a StepResult per step that was looked at."""
    results = []
    for module in ordered:
        for step in module.setup:
            where = f"{module.id}/{step['id']}"
            if step.get("root"):
                # D-022: root work happens only at install and host updates, never here.
                results.append(StepResult(module.id, step["id"], "skipped",
                                          "needs root, so corner up doesn't run it (a host update does)"))
                say(f"setup {where}: skipped: needs root (a host update runs it)")
                break
            if step.get("interactive"):
                if not has_terminal():
                    results.append(StepResult(module.id, step["id"], "skipped",
                                              "asks you something: run corner up in a terminal (ssh -t)"))
                    say(f"setup {where}: skipped: asks you something, so run corner up in a terminal (ssh -t)")
                    break
                say(f"setup {where}: {step['interactive']}")
            script = (module.path / step["run"]).resolve()
            code, lines = run([sys.executable, str(script)], step_env(site, module, step), module.path, timeout,
                              interactive=bool(step.get("interactive")))
            for line in lines[:-1]:
                say(f"  {line}")
            last = lines[-1] if lines else ""
            state = "done" if code == 0 else "skipped" if code == SKIPPED else "failed"
            message = last or ("done" if code == 0 else f"exit {code}")
            results.append(StepResult(module.id, step["id"], state, message))
            say(f"setup {where}: {message}" if state == "done" else f"setup {where}: {state}: {message}")
            if state != "done":
                break
    return results
