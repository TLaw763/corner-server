/**
 * The dock and the deck (D-023 layout): one dock item per turned-on module
 * that has a panel, in the order the install lists them (`site.dock` in
 * hub.json, from site.toml); the deck shows the chosen module's panels.
 */
import type { ReactNode } from "react";
import type { Panel } from "./module";
import type { HubJson, HubJsonModule, ServiceModule, ServicePanel, ActiveModule } from "./config";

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

export function buildDock(config: HubJson, active: ActiveModule[], services: ServiceModule[]): DockItem[] {
  const items: DockItem[] = [];
  for (const meta of config.modules) {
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
  return items
    .map((item, index) => ({ item, index }))
    .sort((a, b) => rank(a.item.id) - rank(b.item.id) || a.index - b.index)
    .map(({ item }) => item);
}

/** The dock item to show: the one asked for (`?m=`), else the first. */
export function pickItem(dock: DockItem[], requested: string | string[] | undefined): DockItem | undefined {
  const id = Array.isArray(requested) ? requested[0] : requested;
  return dock.find((d) => d.id === id) ?? dock[0];
}
