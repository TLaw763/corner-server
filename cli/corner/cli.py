"""Command line: `corner <command>`. Plain messages, exit 1 on any problem."""
import argparse
import getpass
import sys
from pathlib import Path

from . import REPO_ROOT, core_version
from .errors import CornerError
from .hubregistry import write_or_check
from .install import check_installed, install, installed_dir, remove
from .modules import scan
from .render import address, host_facts, plan, render
from .site import load_site
from . import kuma
from . import up as up_mod

DEFAULT_SITE = Path("/srv/corner/site.toml")


def repo_paths(site=None):
    """Modules that come with corner-server: the core services (core/), the
    repo's modules/ and hardware/, plus any folders the site adds (examples and tests)."""
    paths = [REPO_ROOT / "core", REPO_ROOT / "modules", REPO_ROOT / "hardware"]
    if site is not None:
        paths += site.module_paths
    return paths


def search_paths(site=None):
    """Where modules live: repo_paths, then the install's own installed modules (T-015)."""
    paths = repo_paths(site)
    if site is not None:
        paths.append(installed_dir(site))
    return paths


def cmd_check(args):
    site = load_site(args.site)
    ordered, values = plan(site, search_paths(site))
    _, broken = scan(search_paths(site))
    for name in sorted(set(broken) - set(site.answers)):
        print(f"warning: module '{name}' is broken (not used by this site): {broken[name][0]}")
    print(f"ok: {site.path} ({len(ordered)} module{'s' if len(ordered) != 1 else ''})")
    for module in ordered:
        note = "  (has a step that needs the owner to run a sudo command)" if module.needs_root else ""
        print(f"  {module.id} {module.version}{note}")
    return 0


def cmd_render(args):
    site = load_site(args.site)
    written = render(site, search_paths(site), args.out)
    for name, path in written.items():
        print(f"wrote {path}")
    return 0


def cmd_modules(args):
    site = load_site(args.site) if args.site else None
    available, broken = scan(search_paths(site))
    if not available and not broken:
        print("no modules found")
    plugins = installed_dir(site).resolve() if site else None
    for mid, module in sorted(available.items()):
        note = " (installed plugin)" if plugins and module.path.parent == plugins else ""
        print(f"{mid:24} {module.version:8} {module.kind:9} {module.summary}{note}")
    if broken:
        raise CornerError([line for name in sorted(broken) for line in broken[name]])
    return 0


def cmd_module_install(args):
    site = load_site(args.site)
    for line in install(args.source, site, repo_paths(site), upgrade=args.upgrade, enable=args.enable):
        print(line)
    return 0


def cmd_module_remove(args):
    site = load_site(args.site)
    for line in remove(args.id, site, repo_paths(site)):
        print(line)
    return 0


def cmd_module_check(args):
    site = load_site(args.site)
    for line in check_installed(args.id, site, repo_paths(site)):
        print(line)
    return 0


def cmd_hub_registry(args):
    ok, message = write_or_check(check=args.check)
    if not ok:
        raise CornerError(message)
    print(message)
    return 0


def cmd_up(args):
    site = load_site(args.site)
    up_mod.up(site, search_paths(site), pull=args.pull, timeout=args.timeout)
    return 0


def logins_words(words):
    """`corner logins`, `logins kuma`, `logins show kuma`, `logins set kuma`, `logins set`: (action, app).

    The action is "list" (no password shown), "show" (asked for by name: prints the password)
    or "set"."""
    unknown = [w for w in words if w not in ("show", "set", "kuma")]
    if unknown or len(words) > 2 or ("show" in words and "set" in words):
        raise CornerError(f"corner logins: don't know '{' '.join(words)}'; "
                          "use `corner logins`, `corner logins show kuma` or `corner logins set kuma`")
    action = "set" if "set" in words else "show" if "show" in words else "list"
    return action, "kuma"


def login_line(url, login, *, reveal, works=None):
    """One line about a saved login. The password only when asked for (`logins show`)."""
    password = f"password {login[1]}" if reveal else "password hidden (`corner logins show kuma` prints it)"
    status = "login works  " if works else ""
    return f"Uptime Kuma  {url}  {status}user {login[0]}  {password}"


def cmd_logins(args):
    action, _app = logins_words(args.words)
    site = load_site(args.site)
    stack = up_mod.Stack(site.path.parent)
    if action == "set":
        if not sys.stdin.isatty():
            raise CornerError("corner logins set asks for the password: run it in a terminal "
                              "(after ssh into the server)")
        user = input(f"Uptime Kuma username [{kuma.DEFAULT_USER}]: ").strip() or kuma.DEFAULT_USER
        password = getpass.getpass("Uptime Kuma password (not shown): ")
        kuma.set_login(site, stack, user, password)
        print("saved: corner can now use this Uptime Kuma login (in the install's .env, owner-only)")
        return 0
    login = kuma.saved_login(site.data_dir)
    _, values = plan(site, search_paths(site))
    url = address(host_facts()["hostname"], values["core"]["kuma_port"])
    if login is None:
        print(f"Uptime Kuma  {url}  login not known to corner: run `corner logins set kuma` once")
        return 1
    works = None
    if args.check:
        result = kuma.exec_node(stack, kuma.script("login", *login))
        if not result.get("loginOk"):
            print(f"Uptime Kuma  {url}  saved login doesn't work: {result.get('error') or 'refused'}")
            return 1
        works = True
    print(login_line(url, login, reveal=(action == "show"), works=works))
    return 0


def cmd_doctor(args):
    site = load_site(args.site)
    return 1 if up_mod.doctor(site, search_paths(site)) == "fail" else 0


def cmd_down(args):
    up_mod.down(load_site(args.site))
    return 0


def cmd_status(args):
    return 0 if up_mod.status(load_site(args.site)) else 1


def main(argv=None):
    parser = argparse.ArgumentParser(prog="corner", description="Manage a corner-server install.")
    parser.add_argument("--version", action="version", version=f"corner {core_version()}")
    sub = parser.add_subparsers(dest="command", required=True)

    site_help = f"the install's site.toml (default {DEFAULT_SITE})"
    p = sub.add_parser("check", help="check site.toml and the modules it turns on; writes nothing")
    p.add_argument("--site", type=Path, default=DEFAULT_SITE, help=site_help)
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("render", help="write compose.generated.yml, corner.env, hub/hub.json and Homepage's config")
    p.add_argument("--site", type=Path, default=DEFAULT_SITE, help=site_help)
    p.add_argument("--out", type=Path, help="folder to write to (default: next to site.toml)")
    p.set_defaults(func=cmd_render)

    p = sub.add_parser("up", help="render, then start every service and wait until they're healthy")
    p.add_argument("--site", type=Path, default=DEFAULT_SITE, help=site_help)
    p.add_argument("--pull", action="store_true", help="pull every image again first (updates :latest tags)")
    p.add_argument("--timeout", type=int, default=up_mod.HEALTH_WAIT, help="seconds to wait for health")
    p.set_defaults(func=cmd_up)

    p = sub.add_parser("doctor", help="check folders, free space, Docker and ports; changes nothing")
    p.add_argument("--site", type=Path, default=DEFAULT_SITE, help=site_help)
    p.set_defaults(func=cmd_doctor)

    p = sub.add_parser("logins", help="the app logins corner keeps (Uptime Kuma), or give it one")
    p.add_argument("words", nargs="*", metavar="show|set kuma",
                   help="nothing: the login without its password; show: with the password; "
                        "set: give corner a login you made in the app yourself. "
                        "The app: kuma (the only one for now)")
    p.add_argument("--check", action="store_true", help="also check the saved login against the app")
    p.add_argument("--site", type=Path, default=DEFAULT_SITE, help=site_help)
    p.set_defaults(func=cmd_logins)

    p = sub.add_parser("down", help="stop and remove the services' containers (data stays)")
    p.add_argument("--site", type=Path, default=DEFAULT_SITE, help=site_help)
    p.set_defaults(func=cmd_down)

    p = sub.add_parser("status", help="each service's state and health; exit 1 if any isn't running")
    p.add_argument("--site", type=Path, default=DEFAULT_SITE, help=site_help)
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("modules", help="list the modules this checkout has")
    p.add_argument("--site", type=Path, help="also look in the site's module_paths")
    p.set_defaults(func=cmd_modules)

    p = sub.add_parser("module", help="install, remove or re-check a plugin (service module, D-019)")
    msub = p.add_subparsers(dest="action", required=True)
    q = msub.add_parser("install", help="check a module folder or zip and install it into <data_dir>/modules")
    q.add_argument("source", type=Path, help="module folder or .zip")
    q.add_argument("--site", type=Path, default=DEFAULT_SITE, help=site_help)
    q.add_argument("--upgrade", action="store_true", help="replace an installed copy (the old one is kept)")
    q.add_argument("--enable", action="store_true", help="also turn it on in site.toml")
    q.set_defaults(func=cmd_module_install)
    q = msub.add_parser("remove", help="take an installed module out (it must be off in site.toml)")
    q.add_argument("id")
    q.add_argument("--site", type=Path, default=DEFAULT_SITE, help=site_help)
    q.set_defaults(func=cmd_module_remove)
    q = msub.add_parser("check", help="re-run the install checks on an installed module")
    q.add_argument("id")
    q.add_argument("--site", type=Path, default=DEFAULT_SITE, help=site_help)
    q.set_defaults(func=cmd_module_check)

    p = sub.add_parser("hub-registry", help="write hub/src/generated/registry.ts (developers; T-005)")
    p.add_argument("--check", action="store_true", help="only check it is up to date")
    p.set_defaults(func=cmd_hub_registry)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except CornerError as exc:
        print(f"corner {args.command}: {len(exc.problems)} problem{'s' if len(exc.problems) != 1 else ''}",
              file=sys.stderr)
        for line in exc.problems:
            print(f"  - {line}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"corner {args.command}: {exc}", file=sys.stderr)
        return 1
