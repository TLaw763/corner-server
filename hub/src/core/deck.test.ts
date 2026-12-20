import { describe, expect, it } from "vitest";
import { buildDock, pickItem } from "./deck";
import type { ActiveModule, HubJson, HubJsonModule, ServiceModule } from "./config";

const meta = (id: string, name = id): HubJsonModule =>
  ({ id, name, version: "1", kind: "app", provides: [], settings: {}, hub: null });
const panel = (id: string) => ({ id, title: id, render: () => null });

function setup(dock?: string[]) {
  const mods = [meta("core", "Core"), meta("movies", "Movies"), meta("plain"), meta("series", "Series"), meta("plug", "Plugin")];
  const config: HubJson = { schema: 1, core: "0.1.0", site: { name: "Home", ...(dock ? { dock } : {}) }, modules: mods };
  const active: ActiveModule[] = [
    { meta: mods[1], hub: { id: "movies", panels: [panel("lib"), panel("search")] } },
    { meta: mods[2], hub: { id: "plain" } },               // no panels: no dock item
    { meta: mods[3], hub: { id: "series", panels: [panel("lib")] } },
  ];
  const services: ServiceModule[] = [{ meta: mods[4], url: "http://plug:8080", panels: [{ id: "main", title: "Plug", path: "/panel" }] }];
  return buildDock(config, active, services);
}

describe("dock (D-023)", () => {
  it("one item per module with a panel, built-in and plugin panels alike", () => {
    const dock = setup();
    expect(dock.map((d) => d.id)).toEqual(["movies", "series", "plug"]);
    expect(dock[0].panels.map((p) => p.kind + ":" + p.panel.id)).toEqual(["builtin:lib", "builtin:search"]);
    expect(dock[2].panels[0].kind).toBe("service");
  });

  it("follows site.toml's order; modules it doesn't list come after, in hub.json order", () => {
    expect(setup(["plug", "series", "movies"]).map((d) => d.id)).toEqual(["plug", "series", "movies"]);
    expect(setup(["series"]).map((d) => d.id)).toEqual(["series", "movies", "plug"]);
  });

  it("carries a built-in module's icon; plugins have none", () => {
    const config: HubJson = { schema: 1, core: "0.1.0", site: { name: "Home" }, modules: [meta("tv"), meta("plug")] };
    const icon = "tv-icon";
    const dock = buildDock(config, [{ meta: config.modules[0], hub: { id: "tv", icon, panels: [panel("x")] } }],
      [{ meta: config.modules[1], url: "http://plug:8080", panels: [{ id: "main", title: "Plug", path: "/panel" }] }]);
    expect(dock.map((d) => d.icon)).toEqual(["tv-icon", undefined]);
  });

  it("shows the module asked for, else the first; unknown ids fall back", () => {
    const dock = setup();
    expect(pickItem(dock, "series")?.id).toBe("series");
    expect(pickItem(dock, ["plug", "movies"])?.id).toBe("plug");
    expect(pickItem(dock, "nope")?.id).toBe("movies");
    expect(pickItem(dock, undefined)?.id).toBe("movies");
    expect(pickItem([], "x")).toBeUndefined();
  });
});
