"""Work out which modules an install runs, and in what order (ADR-0003 §1 rules)."""
from . import versions
from .errors import CornerError, Problems


def resolve(enabled_ids, available, core_version):
    """Check the enabled modules fit together; return them in dependency order.

    - every enabled id must exist and work with this core version;
    - every `requires` entry must be met by an enabled module's id or `provides`;
    - no enabled module may `conflicts` with another's id or capability;
    - order: required and optional modules first, ties broken by id, so the
      same site always renders the same files.
    Raises CornerError listing every problem.
    """
    p = Problems()
    chosen = {}
    for mid in enabled_ids:
        module = available.get(mid)
        if module is None:
            p.add("site.toml", f"module '{mid}' is turned on but not found (known: {', '.join(sorted(available)) or 'none'})")
            continue
        if not versions.satisfies(core_version, module.core):
            p.add(mid, f"needs core {module.core}, this core is {core_version}")
        chosen[mid] = module
    p.raise_if_any()

    # Who satisfies each name: a module id, or a capability from `provides`.
    providers = {}
    for module in chosen.values():
        providers.setdefault(module.id, set()).add(module.id)
        for cap in module.provides:
            providers.setdefault(cap, set()).add(module.id)

    for module in chosen.values():
        for need in module.requires:
            if need not in providers:
                hint = ""
                if need in available:
                    hint = f": turn on [modules.{need}] in site.toml"
                p.add(module.id, f"requires '{need}', which no enabled module provides{hint}")
        for other in module.conflicts:
            for clash in sorted(providers.get(other, set()) - {module.id}):
                p.add(module.id, f"can't run together with '{clash}'")
    p.raise_if_any()

    # Dependency edges: requires (via providers) and optional (only if enabled).
    deps = {mid: set() for mid in chosen}
    for module in chosen.values():
        for name in list(module.requires) + list(module.optional):
            deps[module.id] |= providers.get(name, set()) - {module.id}

    ordered, done, visiting = [], set(), []

    def visit(mid):
        if mid in done:
            return
        if mid in visiting:
            cycle = visiting[visiting.index(mid):] + [mid]
            raise CornerError(f"modules depend on each other in a loop: {' -> '.join(cycle)}")
        visiting.append(mid)
        for dep in sorted(deps[mid]):
            visit(dep)
        visiting.pop()
        done.add(mid)
        ordered.append(chosen[mid])

    for mid in sorted(chosen):
        visit(mid)
    return ordered
