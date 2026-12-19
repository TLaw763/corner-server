"""Uptime Kuma without its setup screens (T-033).

Kuma has no setting for its first admin account: its setup screen sends the
account over Kuma's live connection (socket.io). Kuma's own container ships
that client (its password-reset tool uses it), so corner runs a short script
there with `docker compose exec`, using Kuma's own Node. The login goes in
on stdin, never on a command line. Its database type comes from
UPTIME_KUMA_DB_TYPE in core/compose.yml, so that screen never shows either.

The login corner made, or the one the owner gave with `corner logins set
kuma`, lives in the install's .env (owner-only): CORNER_CORE__KUMA_USER and
CORNER_CORE__KUMA_PASSWORD. Kuma itself keeps only a hash, so a login made
by hand in Kuma's screen can't be read back; corner says so and asks once.
"""
import json
import os
import secrets
import subprocess
import tempfile
from pathlib import Path

from .errors import CornerError
from .site import read_env

SERVICE = "uptime-kuma"
USER_KEY = "CORNER_CORE__KUMA_USER"
PASSWORD_KEY = "CORNER_CORE__KUMA_PASSWORD"
DEFAULT_USER = "admin"

# Runs inside the Kuma container (`node -`, script on stdin). Prints one JSON line.
SCRIPT = r"""
const ARGS = __ARGS__;
const { io } = require("/app/node_modules/socket.io-client");
const socket = io("http://127.0.0.1:" + (process.env.UPTIME_KUMA_PORT || "3001"), {
  transports: ["websocket"], reconnection: false, timeout: 10000,
});
function done(result) {
  process.stdout.write(JSON.stringify(result) + "\n");
  socket.close();
  process.exit(0);
}
setTimeout(() => done({ ok: false, error: "Kuma didn't answer in time" }), 30000);
socket.on("connect_error", (e) => done({ ok: false, error: "can't connect to Kuma: " + e.message }));
// Kuma attaches its handlers only after it has sent "info" to a new
// connection (server.js: `await sendInfo(socket)` first); anything sent
// before that is dropped. So wait for "info", then ask.
socket.once("info", () => {
  socket.emit("needSetup", (need) => {
    if (ARGS.action === "check") return done({ ok: true, needSetup: need });
    if (need && ARGS.action === "setup") {
      return socket.emit("setup", ARGS.user, ARGS.password, (r) =>
        done({ ok: !!r.ok, needSetup: true, created: !!r.ok, error: r.ok ? undefined : String(r.msg) }));
    }
    if (need) return done({ ok: false, needSetup: true, error: "Kuma has no account yet" });
    socket.emit("login", { username: ARGS.user, password: ARGS.password, token: "" }, (r) =>
      done({ ok: true, needSetup: false, loginOk: !!r.ok, tokenRequired: !!r.tokenRequired,
             error: r.ok ? undefined : String(r.msg || "") }));
  });
});
"""


def script(action, user="", password=""):
    """The Node script for one action: check, setup (if Kuma has no account) or login."""
    args = json.dumps({"action": action, "user": user, "password": password})
    return SCRIPT.replace("__ARGS__", args)


def exec_node(stack, text):
    """Run `text` with Node inside the Kuma container; its last stdout line, parsed."""
    cmd = stack.cmd("exec", "-T", SERVICE, "node", "-")
    try:
        done = subprocess.run(cmd, input=text, capture_output=True, text=True, timeout=60)
    except FileNotFoundError:
        return {"ok": False, "error": "docker isn't installed here"}
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "Kuma didn't answer in time"}
    lines = [line for line in done.stdout.splitlines() if line.strip().startswith("{")]
    if done.returncode != 0 or not lines:
        why = (done.stderr.strip().splitlines() or [f"exit {done.returncode}"])[-1]
        return {"ok": False, "error": f"couldn't run the check in the Kuma container ({why})"}
    try:
        return json.loads(lines[-1])
    except ValueError:
        return {"ok": False, "error": "Kuma's answer wasn't readable"}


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


def saved_login(data_dir):
    env = read_env(Path(data_dir) / ".env")
    if env.get(PASSWORD_KEY):
        return env.get(USER_KEY) or DEFAULT_USER, env[PASSWORD_KEY]
    return None


def ensure(site, stack, *, say=print, run_node=exec_node, make_password=lambda: secrets.token_urlsafe(24)):
    """Give Kuma its admin account if it has none; otherwise check the saved login.
    Never raises for Kuma's own problems: the services are up either way.
    Returns 'created', 'ok', 'manual' (account made by hand, login unknown), 'wrong' or 'failed'."""
    env_file = site.data_dir / ".env"
    state = run_node(stack, script("check"))
    if not state.get("ok"):
        say(f"warn: Uptime Kuma: {state.get('error')}; corner up will try again next time")
        return "failed"
    login = saved_login(site.data_dir)
    if state.get("needSetup"):
        if login is None:
            # Saved before Kuma gets it, so the password can't be lost in between.
            login = (DEFAULT_USER, make_password())
            set_env(env_file, {USER_KEY: login[0], PASSWORD_KEY: login[1]})
        result = run_node(stack, script("setup", *login))
        if not result.get("created"):
            say(f"warn: Uptime Kuma: couldn't make its account ({result.get('error')})")
            return "failed"
        say(f"Uptime Kuma: made its admin login (user {login[0]}); `corner logins` shows the password")
        return "created"
    if login is None:
        say("Uptime Kuma already has an account (made in its own screen), and corner doesn't know its login. "
            "So corner can set Kuma up for you later, run once: corner logins set kuma")
        return "manual"
    result = run_node(stack, script("login", *login))
    if result.get("loginOk"):
        return "ok"
    if result.get("tokenRequired"):
        say("warn: Uptime Kuma: the saved login works but Kuma asks for a 2FA code, so corner can't use it")
        return "wrong"
    if not result.get("ok"):
        say(f"warn: Uptime Kuma: {result.get('error')}")
        return "failed"
    say("warn: Uptime Kuma: the saved login doesn't work any more (password changed in Kuma?). "
        "Run: corner logins set kuma")
    return "wrong"


def set_login(site, stack, user, password, *, run_node=exec_node):
    """Check a login against Kuma, then save it. Raises CornerError if Kuma refuses it."""
    if not user or not password:
        raise CornerError("give both the username and the password")
    if not env_value_ok(user) or not env_value_ok(password):
        raise CornerError("corner can't save a login with a ' in it: change the password in Kuma first")
    result = run_node(stack, script("login", user, password))
    if not result.get("ok"):
        raise CornerError(f"Uptime Kuma: {result.get('error')}")
    if result.get("needSetup"):
        raise CornerError("Uptime Kuma has no account yet: run corner up, which makes one")
    if result.get("tokenRequired"):
        raise CornerError("that login needs a 2FA code in Kuma; corner can't use a login with 2FA")
    if not result.get("loginOk"):
        raise CornerError("Uptime Kuma says that username or password is wrong")
    set_env(site.data_dir / ".env", {USER_KEY: user, PASSWORD_KEY: password})
