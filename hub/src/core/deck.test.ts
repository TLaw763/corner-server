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
    const dock = setup().filter((d) => d.id !== "home");
    expect(dock.map((d) => d.id)).toEqual(["movies", "series", "plug"]);
    expect(dock[0].panels.map((p) => p.kind + ":" + p.panel.id)).toEqual(["builtin:lib", "builtin:search"]);
    expect(dock[2].panels[0].kind).toBe("service");
  });

  it("follows site.toml's order; modules it doesn't list come after, in hub.json order", () => {
    expect(setup(["plug", "series", "movies"]).map((d) => d.id)).toEqual(["plug", "series", "home", "movies"]);
    expect(setup(["series"]).map((d) => d.id)).toEqual(["series", "movies", "home", "plug"]);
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
    expect(pickItem(dock, "nope")?.id).toBe("home");
    expect(pickItem(dock, undefined)?.id).toBe("home");
    expect(pickItem(dock.filter((d) => d.id !== "home"), undefined)?.id).toBe("movies");
    expect(pickItem([], "x")).toBeUndefined();
  });
});

describe("Home (T-035, D-031)", () => {
  const homeOf = (dock: ReturnType<typeof buildDock>) => dock.find((d) => d.id === "home");

  it("sits in the middle; with an odd count, one more module on its left", () => {
    const config: HubJson = { schema: 1, core: "0.1.0", site: { name: "Home" }, modules: ["series", "movies", "a", "b"].map((id) => meta(id)) };
    const active = config.modules.map((m) => ({ meta: m, hub: { id: m.id, panels: [panel("x")] } }));
    expect(buildDock(config, active, []).map((d) => d.id)).toEqual(["series", "movies", "home", "a", "b"]);
    expect(buildDock(config, active.slice(0, 3), []).map((d) => d.id)).toEqual(["series", "movies", "home", "a"]);
    expect(buildDock(config, active.slice(0, 1), []).map((d) => d.id)).toEqual(["series", "home"]);
  });

  it("shows the core's lists, then modules' own Home sections in hub.json order", () => {
    const mods = [meta("core", "Core"), meta("series"), meta("downloads")];
    const config: HubJson = { schema: 1, core: "0.1.0", site: { name: "Home" }, modules: mods };
    const dock = buildDock(config, [
      { meta: mods[1], hub: { id: "series", panels: [panel("lib")] } },
      { meta: mods[2], hub: { id: "downloads", panels: [panel("queue")], home: [panel("now"), panel("requests")] } },
    ], []);
    const home = homeOf(dock)!;
    expect(home.name).toBe("Home");
    expect(home.icon).toBeTruthy();
    expect(home.panels.map((p) => `${p.meta.id}:${p.panel.id}`)).toEqual(
      ["core:resume", "core:next-up", "core:latest", "downloads:now", "downloads:requests"]);
  });

  it("has no Jellyfin lists without a media module, and no Home with nothing to show", () => {
    const mods = [meta("tools"), meta("plug")];
    const config: HubJson = { schema: 1, core: "0.1.0", site: { name: "Home" }, modules: mods };
    const services: ServiceModule[] = [{ meta: mods[1], url: "http://plug:8080", panels: [{ id: "main", title: "Plug", path: "/panel" }] }];
    expect(homeOf(buildDock(config, [{ meta: mods[0], hub: { id: "tools", panels: [panel("x")] } }], services))).toBeUndefined();
    const withHome = buildDock(config, [{ meta: mods[0], hub: { id: "tools", panels: [panel("x")], home: [panel("h")] } }], services);
    expect(homeOf(withHome)!.panels.map((p) => p.panel.id)).toEqual(["h"]);
  });

  it("never lets a module take Home's place", () => {
    const mods = [meta("series"), meta("home", "Fake home")];
    const config: HubJson = { schema: 1, core: "0.1.0", site: { name: "Home" }, modules: mods };
    const dock = buildDock(config, mods.map((m) => ({ meta: m, hub: { id: m.id, panels: [panel("x")] } })), []);
    expect(dock.filter((d) => d.id === "home").map((d) => d.name)).toEqual(["Home"]);
  });
});
