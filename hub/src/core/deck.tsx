/**
 * The dock and the deck (D-023 layout): one dock item per turned-on module
 * that has a panel, in the order the install lists them (`site.dock` in
 * hub.json, from site.toml); the deck shows the chosen module's panels.
 * Home (T-035) is the core's own item, in the middle of the dock as on
 * Clarence, and the one the hub opens on.
 */
import type { ReactNode } from "react";
import type { Panel } from "./module";
import type { HubJson, HubJsonModule, ServiceModule, ServicePanel, ActiveModule } from "./config";
import { HOME_ID, HOME_PANELS } from "./home";
import { kindsOn } from "./media";

export type DeckPanel =
  | { kind: "builtin"; meta: HubJsonModule; panel: Panel }
  | { kind: "service"; meta: HubJsonModule; panel: ServicePanel };

export interface DockItem {
  id: string;
  name: string;
  /** From a built-in module's hub part; plugins have none (the dock shows a letter). */
  icon?: ReactNode;
  panels: DeckPanel[];
}

/** Home's icon: a house, drawn like the modules' (24×24, currentColor). */
const HOME_ICON = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    <path d="M3 11l9-7 9 7" />
    <path d="M5 10v10h5v-6h4v6h5V10" />
  </svg>
);

/**
 * Home's sections: the core's Jellyfin lists when a media module is on, then
 * each module's own (`HubModule.home`) in hub.json's order. Empty: no Home.
 */
function homeItem(config: HubJson, active: ActiveModule[]): DockItem | null {
  const coreMeta: HubJsonModule = config.modules.find((m) => m.id === "core")
    ?? { id: "core", name: "Core", version: config.core, kind: "core", provides: [], settings: {}, hub: null };
  const panels: DeckPanel[] = [];
  if (kindsOn(config.modules.map((m) => m.id)).length) {
    for (const panel of HOME_PANELS) panels.push({ kind: "builtin", meta: coreMeta, panel });
  }
  for (const meta of config.modules) {
    const builtin = active.find((m) => m.meta.id === meta.id);
    for (const panel of builtin?.hub.home ?? []) panels.push({ kind: "builtin", meta, panel });
  }
  return panels.length ? { id: HOME_ID, name: "Home", icon: HOME_ICON, panels } : null;
}

export function buildDock(config: HubJson, active: ActiveModule[], services: ServiceModule[]): DockItem[] {
  const items: DockItem[] = [];
  for (const meta of config.modules) {
    if (meta.id === HOME_ID) continue;   // reserved for the core's Home (`corner` refuses the id too)
    const panels: DeckPanel[] = [];
    const builtin = active.find((m) => m.meta.id === meta.id);
    for (const panel of builtin?.hub.panels ?? []) panels.push({ kind: "builtin", meta, panel });
    const plugin = services.find((s) => s.meta.id === meta.id);
    for (const panel of plugin?.panels ?? []) panels.push({ kind: "service", meta, panel });
    if (panels.length) items.push({ id: meta.id, name: meta.name || meta.id, icon: builtin?.hub.icon, panels });
  }
  // The install's order first; anything it doesn't list (the core, modules
  // pulled in as dependencies) keeps hub.json's order after those.
  const order = Array.isArray(config.site.dock) ? config.site.dock : [];
  const rank = (id: string) => {
    const i = order.indexOf(id);
    return i === -1 ? order.length : i;
  };
  const sorted = items
    .map((item, index) => ({ item, index }))
    .sort((a, b) => rank(a.item.id) - rank(b.item.id) || a.index - b.index)
    .map(({ item }) => item);
  // Home in the middle (D-023, Clarence's dock); with an odd count, one more
  // module on its left: watching on the left, the rest on the right.
  const home = homeItem(config, active);
  if (home) sorted.splice(Math.ceil(sorted.length / 2), 0, home);
  return sorted;
}

/** The dock item to show: the one asked for (`?m=`), else Home, else the first. */
export function pickItem(dock: DockItem[], requested: string | string[] | undefined): DockItem | undefined {
  const id = Array.isArray(requested) ? requested[0] : requested;
  return dock.find((d) => d.id === id) ?? dock.find((d) => d.id === HOME_ID) ?? dock[0];
}
