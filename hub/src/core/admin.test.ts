import { describe, expect, it } from "vitest";
import { adminView, imageVersion } from "./admin";
import type { HubJson, HubJsonModule, HubPart } from "./config";
import type { Registry } from "./module";

const meta = (id: string, hub: HubPart | null = null, name = id): HubJsonModule =>
  ({ id, name, version: "1.2.0", kind: "app", provides: [], settings: {}, hub });

const registry: Registry = {
  web: { id: "web" },
  wrong: { id: "other" },
  spare: { id: "spare" },
};

function config(modules: HubJsonModule[], hostname?: string): HubJson {
  return { schema: 1, core: "0.1.0", site: { name: "Home", ...(hostname !== undefined ? { hostname } : {}) }, modules };
}

describe("admin view (T-023 step 2)", () => {
  it("gives each turned-on module its state, in hub.json order", () => {
    const view = adminView(config([
      meta("core", null, "Core"),
      meta("web", { mode: "builtin", entry: "hub/index.tsx" }, "Web"),
      meta("old", { entry: "hub/index.tsx" }),               // hub.json from before T-015: no mode
      meta("gone", { mode: "builtin", entry: "hub/index.tsx" }),
      meta("wrong", { mode: "builtin", entry: "hub/index.tsx" }),
      meta("plug", { mode: "service", url: "http://plug:8080", panels: [] }),
      meta("badplug", { mode: "service", url: "ftp://x" }),
    ], "brook"), registry, "0.1.0-rc.2");
    expect(view.modules.map((m) => `${m.id}:${m.state}`)).toEqual([
      "core:on", "web:builtin", "old:missing", "gone:missing", "wrong:missing", "plug:plugin", "badplug:missing", "spare:off",
    ]);
    expect(view.modules[0]).toMatchObject({ name: "Core", version: "1.2.0", kind: "app" });
    expect(view.modules.find((m) => m.id === "wrong")?.detail).toContain("'other'");
    expect(view.modules.find((m) => m.id === "plug")?.detail).toContain("http://plug:8080");
    expect(view.modules.find((m) => m.id === "badplug")?.detail).toContain("isn't http");
    expect(view).toMatchObject({ core: "0.1.0", image: "0.1.0-rc.2", site: "Home", hostname: "brook" });
  });

  it("lists modules compiled in but not turned on as off, sorted, after the rest", () => {
    const view = adminView(config([]), { b: { id: "b" }, a: { id: "a" } }, "dev");
    expect(view.modules.map((m) => `${m.id}:${m.state}`)).toEqual(["a:off", "b:off"]);
  });

  it("an id like a built-in object property isn't taken for a compiled-in module", () => {
    const view = adminView(config([meta("constructor", { mode: "builtin", entry: "x" })]), {}, "dev");
    expect(view.modules[0].state).toBe("missing");
  });

  it("hostname: none in older hub.json, blank ignored", () => {
    expect(adminView(config([]), {}, "dev").hostname).toBeNull();
    expect(adminView(config([], "  "), {}, "dev").hostname).toBeNull();
  });

  it("image version comes from the image, else dev", () => {
    expect(imageVersion({ CORNER_IMAGE_VERSION: "0.1.0-rc.2" })).toBe("0.1.0-rc.2");
    expect(imageVersion({ CORNER_IMAGE_VERSION: " " })).toBe("dev");
    expect(imageVersion({})).toBe("dev");
  });
});
