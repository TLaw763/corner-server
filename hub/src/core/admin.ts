/**
 * What the admin page shows (T-023 step 2): which core and hub image this is,
 * the install's name and host, and every module with its state. Pure, so the
 * page stays a thin view and the states are tested here.
 */
import { isService, serviceProblem, type HubJson, type HubJsonModule } from "./config";
import type { Registry } from "./module";

/**
 * - `builtin`: turned on, its hub part is compiled into this image.
 * - `plugin`: turned on, runs in its own container; the hub frames it (D-019).
 * - `on`: turned on, has no hub part (works in the background).
 * - `missing`: turned on, but this hub can't show it (an update may add it, or the plugin is set up wrong).
 * - `off`: compiled into this image, not turned on for this install.
 */
export type ModuleState = "builtin" | "plugin" | "on" | "missing" | "off";

export interface AdminModule {
  id: string;
  name: string;
  /** From module.toml; empty for a module that isn't turned on (hub.json doesn't list it). */
  version: string;
  kind: string;
  state: ModuleState;
  /** One plain sentence for the state. */
  detail: string;
}

export interface AdminView {
  core: string;
  image: string;
  site: string;
  hostname: string | null;
  modules: AdminModule[];
}

export const STATE_LABELS: Record<ModuleState, string> = {
  builtin: "Built in",
  plugin: "Plugin",
  on: "On",
  missing: "Missing",
  off: "Off",
};

/** The image's version, baked in at build time (Dockerfile `CORNER_IMAGE_VERSION`); "dev" outside an image. */
export function imageVersion(env: Record<string, string | undefined> = process.env): string {
  const v = (env.CORNER_IMAGE_VERSION ?? "").trim();
  return v || "dev";
}

function stateOf(m: HubJsonModule, registry: Registry): Pick<AdminModule, "state" | "detail"> {
  if (isService(m)) {
    const problem = serviceProblem(m);
    return problem
      ? { state: "missing", detail: `The hub can't show this plugin: ${problem}.` }
      : { state: "plugin", detail: `Runs in its own container at ${m.hub!.url}; the hub frames its panels.` };
  }
  if (!m.hub?.entry) return { state: "on", detail: "Has no hub part; works in the background." };
  const hub = Object.hasOwn(registry, m.id) ? registry[m.id] : undefined;
  if (!hub) return { state: "missing", detail: "Not in this hub version. An update may add it." };
  if (hub.id !== m.id) return { state: "missing", detail: `Its hub part says id '${hub.id}', so the hub doesn't show it.` };
  return { state: "builtin", detail: "Part of this hub image." };
}

export function adminView(config: HubJson, registry: Registry, image: string): AdminView {
  const modules: AdminModule[] = config.modules.map((m) => ({
    id: m.id,
    name: m.name || m.id,
    version: m.version ?? "",
    kind: m.kind ?? "",
    ...stateOf(m, registry),
  }));
  const on = new Set(config.modules.map((m) => m.id));
  for (const id of Object.keys(registry).sort()) {
    if (on.has(id)) continue;
    modules.push({ id, name: id, version: "", kind: "", state: "off", detail: "In this hub image, not turned on for this server." });
  }
  const hostname = typeof config.site.hostname === "string" && config.site.hostname.trim() ? config.site.hostname.trim() : null;
  return { core: config.core, image, site: config.site.name, hostname, modules };
}
