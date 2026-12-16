"""Command line: `corner <command>`. Plain messages, exit 1 on any problem."""
import argparse
import sys
from pathlib import Path

from . import REPO_ROOT, core_version
from .errors import CornerError
from .hubregistry import write_or_check
from .modules import scan
from .render import plan, render
from .site import load_site

DEFAULT_SITE = Path("/srv/corner/site.toml")


def search_paths(site=None):
    """Where modules live: the repo's modules/ and hardware/, plus any the site adds."""
    paths = [REPO_ROOT / "modules", REPO_ROOT / "hardware"]
    if site is not None:
        paths += site.module_paths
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
    for mid, module in sorted(available.items()):
        print(f"{mid:24} {module.version:8} {module.kind:9} {module.summary}")
    if broken:
        raise CornerError([line for name in sorted(broken) for line in broken[name]])
    return 0


def cmd_hub_registry(args):
    ok, message = write_or_check(check=args.check)
    if not ok:
        raise CornerError(message)
    print(message)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="corner", description="Manage a corner-server install.")
    parser.add_argument("--version", action="version", version=f"corner {core_version()}")
    sub = parser.add_subparsers(dest="command", required=True)

    site_help = f"the install's site.toml (default {DEFAULT_SITE})"
    p = sub.add_parser("check", help="check site.toml and the modules it turns on; writes nothing")
    p.add_argument("--site", type=Path, default=DEFAULT_SITE, help=site_help)
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("render", help="write compose.generated.yml, corner.env and hub.json")
    p.add_argument("--site", type=Path, default=DEFAULT_SITE, help=site_help)
    p.add_argument("--out", type=Path, help="folder to write to (default: next to site.toml)")
    p.set_defaults(func=cmd_render)

    p = sub.add_parser("modules", help="list the modules this checkout has")
    p.add_argument("--site", type=Path, help="also look in the site's module_paths")
    p.set_defaults(func=cmd_modules)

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
