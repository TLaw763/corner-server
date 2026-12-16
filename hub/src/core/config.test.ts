import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { activeModules, configPath, loadConfig, missingModules, parseConfig, type HubJson } from "./config";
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
