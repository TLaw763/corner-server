"""Run modules' [[setup]] steps (ADR-0003 §2, T-024).

`corner up` runs them once the services are healthy, module by module in
dependency order, each module's steps in the order module.toml lists them.
A step is a Python script in the module folder, run on the server as the
install's user, never as root (D-022). Steps must be idempotent: corner runs
them on every `corner up`, and a step that finds its work done says so and
exits 0.

What a step gets (environment): everything in corner.env and the install's
.env (CORNER_*, secrets included), CORNER_MODULE and CORNER_STEP, and
PYTHONPATH so it can `from corner import setupkit`. Its exit code:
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
from .site import read_env

SKIPPED = 2
STEP_TIMEOUT = 300


@dataclass
class StepResult:
    module: str
    step: str
    state: str      # "done", "skipped" or "failed"
    message: str    # the step's last line, or why corner didn't run it


def step_env(site, module, step):
    env = dict(os.environ)
    env.update(read_env(site.path.parent / "corner.env"))
    env.update(read_env(site.data_dir / ".env"))
    env["CORNER_MODULE"] = module.id
    env["CORNER_STEP"] = step["id"]
    env["PYTHONPATH"] = str(REPO_ROOT / "cli")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def run_script(cmd, env, cwd, timeout):
    """Run one step: (exit code, output lines). Output is stdout and stderr together."""
    try:
        done = subprocess.run(cmd, env=env, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 1, [f"didn't finish within {timeout} s"]
    lines = (done.stdout + done.stderr).splitlines()
    return done.returncode, [line for line in lines if line.strip()]


def run_steps(site, ordered, *, say=print, run=run_script, timeout=STEP_TIMEOUT):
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
                say(f"setup {where}: {step['interactive']}")
            script = (module.path / step["run"]).resolve()
            code, lines = run([sys.executable, str(script)], step_env(site, module, step), module.path, timeout)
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
