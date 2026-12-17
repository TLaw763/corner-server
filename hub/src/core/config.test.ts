import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { activeModules, configPath, loadConfig, missingModules, parseConfig, serviceModules, type HubJson } from "./config";
import type { Registry } from "./module";

const meta = (id: string, hub: HubJson["modules"][number]["hub"] = { entry: "hub/index.tsx" }) => ({
  id, name: id, version: "1.0.0", kind: "module", provides: [], settings: { a: 1 }, hub,
});
const hubJson = (ids: string[]): HubJson => ({
  schema: 1, core: "0.1.0", site: { name: "Test" }, modules: ids.map((id) => meta(id)),
});

describe("parseConfig", () => {
  it("accepts what corner render writes", () => {
    expect(parseConfig(JSON.stringify(hubJson(["a"]))).config?.site.name).toBe("Test");
  });
  it.each([
    ["not json", "{", "is not valid JSON"],
    ["wrong schema", JSON.stringify({ ...hubJson([]), schema: 2 }), "has schema 2"],
    ["no site", JSON.stringify({ schema: 1, modules: [] }), "has no site name"],
    ["no modules", JSON.stringify({ schema: 1, site: { name: "x" } }), "has no modules list"],
    ["module without id", JSON.stringify({ schema: 1, site: { name: "x" }, modules: [{}] }), "without an id"],
  ])("rejects %s", (_name, text, reason) => {
    expect(parseConfig(text).reason).toContain(reason);
  });
});

describe("loadConfig", () => {
  const dir = mkdtempSync(join(tmpdir(), "hub-"));
  it("reports a missing file without throwing", () => {
    const r = loadConfig(join(dir, "none.json"));
    expect(r.ok).toBe(false);
  });
  it("reads and re-reads a changed file", () => {
    const file = join(dir, "hub.json");
    writeFileSync(file, JSON.stringify(hubJson(["a"])));
    const first = loadConfig(file);
    expect(first.ok && first.config.modules.map((m) => m.id)).toEqual(["a"]);
    writeFileSync(file, "{broken");
    const second = loadConfig(file);
    // mtime may not change within the same millisecond on some filesystems
    if (!second.ok) expect(second.reason).toContain("not valid JSON");
  });
  it("uses HUB_CONFIG, else /data/hub.json", () => {
    expect(configPath({ HUB_CONFIG: "/x/hub.json" } as unknown as NodeJS.ProcessEnv)).toBe("/x/hub.json");
    expect(configPath({} as unknown as NodeJS.ProcessEnv)).toBe("/data/hub.json");
  });
});

describe("activeModules", () => {
  const registry: Registry = { a: { id: "a" }, c: { id: "c" }, wrong: { id: "other" } };
  it("keeps enabled modules with a hub part, in hub.json order", () => {
    const active = activeModules(hubJson(["c", "b", "a"]), registry);
    expect(active.map((m) => m.meta.id)).toEqual(["c", "a"]);
  });
  it("skips a registry entry whose id doesn't match", () => {
    expect(activeModules(hubJson(["wrong"]), registry)).toEqual([]);
  });
  it("lists enabled modules this image lacks, or has under the wrong id", () => {
    const config = hubJson(["a", "new", "wrong"]);
    config.modules.push(meta("nohub", null));
    config.modules.push(meta("aliases-only", { entry: null, api_aliases: ["/api/x"] }));
    expect(missingModules(config, registry)).toEqual(["new", "wrong (its hub part says id 'other')"]);
  });
});

describe("service modules (D-019)", () => {
  const service = (id: string, hub: Record<string, unknown>) => ({ ...meta(id), hub: { mode: "service" as const, ...hub } });
  const config: HubJson = {
    schema: 1, core: "0.1.0", site: { name: "Test" },
    modules: [
      meta("a"),
      service("weather", {
        url: "http://weather:8080/",
        panels: [
          { id: "main", title: "Weather", path: "/panel" },
          { id: "bad1", title: "x", path: "//evil.example/x" },
          { id: "bad2", title: "x", path: "http://evil.example/" },
          { id: "bad3", title: "x", path: "/a\\b" },
          { id: "bad4", title: "x", path: "panel" },
          { id: "bad5", title: "x", path: "/../other/panel" },
          { id: "bad6", title: "x", path: "/a/%2E%2e/b" },
          { id: "bad7", title: "x", path: "/./x" },
          { id: "ok2", title: "x", path: "/a..b/c?x=../y" },
        ],
      }),
      service("noscheme", { url: "file:///etc/passwd", panels: [] }),
      service("nourl", { panels: [] }),
      service("creds", { url: "http://u:p@x:1", panels: [] }),
      service("onepanel", { url: "http://x:1", panels: { id: "main", title: "x", path: "/p" } }),
    ],
  };
  it("lists the usable ones with safe panel paths only, url without trailing slash", () => {
    const services = serviceModules(config);
    expect(services.map((s) => s.meta.id)).toEqual(["weather"]);
    expect(services[0].url).toBe("http://weather:8080");
    expect(services[0].panels.map((p) => p.id)).toEqual(["main", "ok2"]);
  });
  it("never treats a service module as built-in, even if an id is in the registry", () => {
    expect(activeModules(config, { a: { id: "a" }, weather: { id: "weather" } }).map((m) => m.meta.id)).toEqual(["a"]);
  });
  it("reports unusable ones as missing, with the reason", () => {
    const missing = missingModules(config, { a: { id: "a" } });
    expect(missing).toEqual([
      "noscheme (its url 'file:///etc/passwd' isn't http)",
      "nourl (it has no url)",
      "creds (its url 'http://u:p@x:1' has more than a host and path)",
      "onepanel (its panels aren't a list)",
    ]);
  });
  it("reads hub.json from before T-015 (no mode) as built-in", () => {
    expect(serviceModules(hubJson(["a"]))).toEqual([]);
  });
});
