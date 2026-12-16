/** The hub's view of this install: hub.json + the modules compiled into this image. */
import { registry } from "../generated/registry";
import { activeModules, loadConfig, missingModules, type ActiveModule, type HubJson } from "./config";

export type HubState =
  | { ok: true; config: HubJson; active: ActiveModule[]; missing: string[] }
  | { ok: false; reason: string; path: string };

export function hubState(): HubState {
  const loaded = loadConfig();
  if (!loaded.ok) return loaded;
  return {
    ok: true,
    config: loaded.config,
    active: activeModules(loaded.config, registry),
    missing: missingModules(loaded.config, registry),
  };
}
