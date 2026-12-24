"""Command line: `corner <command>`. Plain messages, exit 1 on any problem."""
import argparse
import getpass
import sys
from pathlib import Path

from . import REPO_ROOT, core_version
from .doctor import FAIL_FREE_GB
from .errors import CornerError
from .hubregistry import write_or_check
from .install import check_installed, install, installed_dir, remove
from .modules import scan
from .render import address, host_facts, plan, render
from .site import Site, load_site
from . import backup, jellyfin, kuma, nightly, seerr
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


APPS = ("kuma", "jellyfin", "seerr")


def logins_words(words):
    """`corner logins [show|set] [kuma|jellyfin|seerr]`: (action, app or None for all).

    The action is "list" (no password shown), "show" (asked for by name: prints
    the password or key) or "set" (needs an app)."""
    unknown = [w for w in words if w not in ("show", "set") + APPS]
    apps = [w for w in words if w in APPS]
    if unknown or len(words) > 2 or len(apps) > 1 or ("show" in words and "set" in words):
        raise CornerError(f"corner logins: don't know '{' '.join(words)}'; use `corner logins`, "
                          "`corner logins show kuma` or `corner logins set kuma|jellyfin|seerr`")
    action = "set" if "set" in words else "show" if "show" in words else "list"
    app = apps[0] if apps else None
    if action in ("set", "show") and app is None:
        app = "kuma"   # before T-024 `corner logins set|show` meant Kuma; a key is shown only when named
    return action, app


def login_line(url, login, *, reveal, works=None):
    """One line about a saved login. The password only when asked for (`logins show`)."""
    password = f"password {login[1]}" if reveal else "password hidden (`corner logins show kuma` prints it)"
    status = "login works  " if works else ""
    return f"Uptime Kuma  {url}  {status}user {login[0]}  {password}"


def jellyfin_line(url, key, *, reveal, works=None):
    shown = f"key {key}" if reveal else "key hidden (`corner logins show jellyfin` prints it)"
    status = "key works  " if works else ""
    return f"Jellyfin     {url}  {status}API key \"{jellyfin.KEY_NAME}\"  {shown}"


def ask_login(app_name, default_user=""):
    if not sys.stdin.isatty():
        raise CornerError("corner logins set asks for the password: run it in a terminal "
                          "(after ssh into the server)")
    prompt = f"{app_name} username" + (f" [{default_user}]" if default_user else "") + ": "
    user = input(prompt).strip() or default_user
    return user, getpass.getpass(f"{app_name} password (not shown): ")


def kuma_login(site, stack, url, action, check):
    login = kuma.saved_login(site.data_dir)
    if login is None:
        print(f"Uptime Kuma  {url}  login not known to corner: run `corner logins set kuma` once")
        return 1
    works = None
    if check:
        result = kuma.exec_node(stack, kuma.script("login", *login))
        if not result.get("loginOk"):
            print(f"Uptime Kuma  {url}  saved login doesn't work: {result.get('error') or 'refused'}")
            return 1
        works = True
    print(login_line(url, login, reveal=(action == "show"), works=works))
    return 0


def jellyfin_login(site, url, local, action, check, *, asked):
    """`asked`: Jellyfin was named (`corner logins jellyfin`). In the overall
    list, a key not made yet is information, not a failure."""
    key = jellyfin.saved_key(site.data_dir)
    if key is None:
        print(f"Jellyfin     {url}  no API key yet: run `corner logins set jellyfin` once (D-024)")
        return 1 if asked else 0
    works = None
    if check:
        try:
            ok = jellyfin.check_key(local, key)
        except CornerError as err:
            print(f"Jellyfin     {url}  can't check the key: {err}")
            return 1
        if not ok:
            print(f"Jellyfin     {url}  the saved API key doesn't work (deleted in Jellyfin?): "
                  "run `corner logins set jellyfin`")
            return 1
        works = True
    print(jellyfin_line(url, key, reveal=(action == "show"), works=works))
    return 0


def seerr_login(site, url, local, check, *, asked):
    """Seerr's owner account (D-029): there or not. No password is kept, so
    `show` has nothing more to print than the list."""
    key = seerr.saved_key(site.data_dir)
    if key is None:
        print(f"Seerr        {url}  no key yet: run corner up (it makes one)")
        return 1 if asked else 0
    if not check:
        print(f"Seerr        {url}  corner's API key is set (`--check` asks Seerr whether its owner account exists)")
        return 0
    try:
        owner = seerr.has_owner(local, key)
    except CornerError as err:
        print(f"Seerr        {url}  can't check: {err}")
        return 1
    if not owner:
        print(f"Seerr        {url}  no owner account yet: run `corner logins set seerr` once (D-029)")
        return 1 if asked else 0
    print(f"Seerr        {url}  owner account set, corner's key works")
    return 0


def cmd_logins(args):
    action, app = logins_words(args.words)
    site = load_site(args.site)
    stack = up_mod.Stack(site.path.parent)
    _, values = plan(site, search_paths(site))
    hostname = host_facts()["hostname"]
    jf_port = values["core"]["jellyfin_port"]
    jf_local = f"http://127.0.0.1:{jf_port}"
    if action == "set" and app == "kuma":
        user, password = ask_login("Uptime Kuma", kuma.DEFAULT_USER)
        kuma.set_login(site, stack, user, password)
        print("saved: corner can now use this Uptime Kuma login (in the install's .env, owner-only)")
        return 0
    downloads = values.get("downloads")
    seerr_local = f"http://127.0.0.1:{downloads['seerr_port']}" if downloads else None
    if action == "set" and app == "seerr":
        if not downloads:
            raise CornerError("Seerr comes with the downloads module: turn on [modules.downloads], run corner up, then this")
        key = seerr.saved_key(site.data_dir)
        if key is None:
            raise CornerError("no Seerr key yet: run corner up first (it makes one and starts Seerr)")
        if seerr.has_owner(seerr_local, key):
            print("Seerr already has its owner account: nothing to do (corner up sets up the rest)")
            return 0
        print("Seerr's owner is a Jellyfin admin: corner signs in to Seerr with that login once; "
              "it keeps no password.")
        user, password = ask_login("Jellyfin admin")
        seerr.set_owner(seerr_local, key, jf_local, user, password)
        print(f"Seerr's owner account is {user}. Run corner up: it sets up the rest of Seerr.")
        return 0
    if action == "set":
        print("corner signs in to Jellyfin once to make an API key named \"corner\"; "
              "it keeps only the key, never the password.")
        user, password = ask_login("Jellyfin admin")
        jellyfin.set_login(site, jf_local, user, password)
        print("saved: Jellyfin API key \"corner\" (in the install's .env, owner-only). Run corner up to use it.")
        return 0
    code = 0
    if app in (None, "kuma"):
        code |= kuma_login(site, stack, address(hostname, values["core"]["kuma_port"]), action, args.check)
    if app in (None, "jellyfin"):
        code |= jellyfin_login(site, address(hostname, jf_port), jf_local, action, args.check, asked=(app == "jellyfin"))
    if app == "seerr" and not downloads:
        print("Seerr        comes with the downloads module, which isn't on")
        return 1
    if app in (None, "seerr") and downloads:
        code |= seerr_login(site, address(hostname, downloads["seerr_port"]), seerr_local, args.check,
                            asked=(app == "seerr"))
    return code


def cmd_doctor(args):
    site = load_site(args.site)
    return 1 if up_mod.doctor(site, search_paths(site)) == "fail" else 0


def cmd_down(args):
    up_mod.down(load_site(args.site))
    return 0


def cmd_status(args):
    return 0 if up_mod.status(load_site(args.site)) else 1


def core_values(site):
    """The [core] settings. Plugins aren't re-checked: that needs Docker, and a
    backup must work without it."""
    _, values = plan(site, search_paths(site), check_plugins=False)
    if "core" not in values:
        raise CornerError("this checkout has no core services (core/module.toml), so there's nothing to back up")
    return values["core"]


def cmd_backup(args):
    site = load_site(args.site)
    if args.list:
        backup.print_list(site)
        return 0
    core = core_values(site)
    if args.nightly:
        # Usually nothing: the last run did it. After lowering the numbers to make
        # room, this is what makes the room. The newest is always kept.
        backup.prune(site, core["backup_daily"], core["backup_weekly"])
    modules, _ = scan(repo_paths(site))   # also those turned off: their data is still there
    backup.make(site, list(modules.values()), kind="nightly" if args.nightly else "manual",
                min_free_gb=core["min_free_gb"])
    if args.nightly:
        backup.prune(site, core["backup_daily"], core["backup_weekly"])
    backup.write_status(site, core["backup_nightly"] and nightly.is_on(site))
    return 0


def site_to_restore(path):
    """The install to restore onto. Its site.toml may be the very thing that's
    broken, or not there yet on a new disk, so only its folder is needed."""
    path = Path(path).resolve()
    try:
        return load_site(path)
    except CornerError as exc:
        print(f"note: {exc.problems[0]}")
        print(f"note: using the folder it is in, {path.parent}, as the data folder")
        return Site(path=path, name="", data_dir=path.parent, compose_project="corner")


def cmd_restore(args):
    if bool(args.name) == args.undo:
        raise CornerError("corner restore needs a backup's name (corner backup --list shows them), or --undo")
    site = site_to_restore(args.site)
    free = site.core.get("min_free_gb")   # not checked against the schema: a mistake there mustn't stop a restore
    free = free if type(free) is int and free > 0 else FAIL_FREE_GB
    stopped = []

    def stop():
        if (site.path.parent / "compose.generated.yml").is_file():   # not on a new machine
            up_mod.down(site)
        stopped.append(True)

    def confirm():
        if args.yes:
            return True
        if not sys.stdin.isatty():
            raise CornerError("corner restore asks before it changes anything: run it in a terminal, or add --yes")
        return input("Go ahead? [y/N] ").strip().lower() in ("y", "yes")

    try:
        if args.undo:
            done = backup.undo(site, stop=stop, confirm=confirm)
        else:
            done = backup.restore(site, backup.find(site, args.name), stop=stop, confirm=confirm,
                                  min_free_gb=free)
    except CornerError as exc:
        raise CornerError(exc.problems + (["the services are stopped: corner up starts them"] if stopped else []))
    if done is None:
        print("nothing changed")
        return 1
    try:
        site = load_site(args.site)   # the restored one
        up_mod.up(site, search_paths(site))
    except CornerError as exc:
        raise CornerError(["the backup is back in place, but corner up didn't finish:"] + exc.problems)
    return 0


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

    p = sub.add_parser("logins", help="the app logins and keys corner keeps (Uptime Kuma, Jellyfin, Seerr), or give it one")
    p.add_argument("words", nargs="*", metavar="show|set kuma|jellyfin|seerr",
                   help="nothing: each login without its password or key; show: with it; "
                        "set kuma: give corner a Kuma login you made yourself; "
                        "set jellyfin: sign in once as a Jellyfin admin so corner makes its API key (D-024); "
                        "set seerr: sign in once as a Jellyfin admin to make Seerr's owner account (D-029)")
    p.add_argument("--check", action="store_true", help="also check each saved login or key against its app")
    p.add_argument("--site", type=Path, default=DEFAULT_SITE, help=site_help)
    p.set_defaults(func=cmd_logins)

    p = sub.add_parser("down", help="stop and remove the services' containers (data stays)")
    p.add_argument("--site", type=Path, default=DEFAULT_SITE, help=site_help)
    p.set_defaults(func=cmd_down)

    p = sub.add_parser("status", help="each service's state and health; exit 1 if any isn't running")
    p.add_argument("--site", type=Path, default=DEFAULT_SITE, help=site_help)
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("backup", help="save settings and app databases into <data_dir>/backups; services keep running")
    p.add_argument("--list", action="store_true", help="show the backups there are; makes none")
    p.add_argument("--nightly", action="store_true",
                   help="as the nightly timer runs it: then removes nightly backups past what's kept")
    p.add_argument("--site", type=Path, default=DEFAULT_SITE, help=site_help)
    p.set_defaults(func=cmd_backup)

    p = sub.add_parser("restore", help="put a backup back; what it replaces is kept, and --undo puts that back")
    p.add_argument("name", nargs="?", help="a name from corner backup --list, or the path of a copied backup file")
    p.add_argument("--undo", action="store_true", help="put back what the latest restore replaced")
    p.add_argument("--yes", action="store_true", help="don't ask first")
    p.add_argument("--site", type=Path, default=DEFAULT_SITE, help=site_help)
    p.set_defaults(func=cmd_restore)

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
