/**
 * Read hub.json (written by `corner render`, T-004) and work out which
 * modules this hub shows. Never throws: a missing or broken file becomes a
 * plain message on the page.
 */
import { readFileSync, statSync } from "node:fs";
import type { HubModule, Registry, Settings } from "./module";

export const HUB_SCHEMA = 1;
export const DEFAULT_CONFIG_PATH = "/data/hub.json";

export interface HubJsonModule {
  id: string;
  name: string;
  version: string;
  kind: string;
  provides: string[];
  settings: Settings;
  hub: { entry?: string | null; api_aliases?: string[] } | null;
}

export interface HubJson {
  schema: number;
  core: string;
  site: { name: string };
  modules: HubJsonModule[];
}

export interface ActiveModule {
  meta: HubJsonModule;
  hub: HubModule;
}

export type LoadResult =
  | { ok: true; config: HubJson; path: string }
  | { ok: false; reason: string; path: string };

export function configPath(env: NodeJS.ProcessEnv = process.env): string {
  return env.HUB_CONFIG || DEFAULT_CONFIG_PATH;
}

/** Check the shape of a parsed hub.json. Returns a reason, or null if fine. */
export function shapeProblem(data: unknown): string | null {
  if (typeof data !== "object" || data === null) return "is not a JSON object";
  const d = data as Record<string, unknown>;
  if (d.schema !== HUB_SCHEMA) return `has schema ${String(d.schema)}, this hub reads schema ${HUB_SCHEMA}`;
  const site = d.site as Record<string, unknown> | undefined;
  if (typeof site !== "object" || site === null || typeof site.name !== "string") return "has no site name";
  if (!Array.isArray(d.modules)) return "has no modules list";
  for (const m of d.modules as unknown[]) {
    const mod = m as Record<string, unknown>;
    if (typeof mod !== "object" || mod === null || typeof mod.id !== "string") return "has a module without an id";
    if (typeof mod.settings !== "object" || mod.settings === null) return `module ${mod.id} has no settings table`;
  }
  return null;
}

export function parseConfig(text: string): { config?: HubJson; reason?: string } {
  let data: unknown;
  try {
    data = JSON.parse(text);
  } catch {
    return { reason: "is not valid JSON" };
  }
  const problem = shapeProblem(data);
  return problem ? { reason: problem } : { config: data as HubJson };
}

// Re-read only when the file changes: `corner render` replaces it in place.
let cache: { path: string; mtimeMs: number; result: LoadResult } | null = null;

export function loadConfig(path: string = configPath()): LoadResult {
  let mtimeMs: number;
  try {
    mtimeMs = statSync(/*turbopackIgnore: true*/ path).mtimeMs;
  } catch {
    return { ok: false, path, reason: `no hub.json at ${path}` };
  }
  if (cache && cache.path === path && cache.mtimeMs === mtimeMs) return cache.result;
  let result: LoadResult;
  try {
    const parsed = parseConfig(readFileSync(/*turbopackIgnore: true*/ path, "utf8"));
    result = parsed.config
      ? { ok: true, path, config: parsed.config }
      : { ok: false, path, reason: `hub.json ${parsed.reason}` };
  } catch (err) {
    result = { ok: false, path, reason: `can't read ${path}: ${(err as Error).message}` };
  }
  cache = { path, mtimeMs, result };
  return result;
}

/**
 * Modules the hub shows: enabled in hub.json (corner only writes enabled ones)
 * and with a built-in hub part in this image. Keeps hub.json's order, which is
 * dependency order.
 */
export function activeModules(config: HubJson, registry: Registry): ActiveModule[] {
  const out: ActiveModule[] = [];
  for (const meta of config.modules) {
    const hub = registry[meta.id];
    if (hub && hub.id === meta.id) out.push({ meta, hub });
  }
  return out;
}

/**
 * Modules hub.json turns on with a built-in hub part (`entry`) that this
 * image can't show: not compiled in (an update may add it), or compiled in
 * under a different id (a module author's mistake). Each with a reason.
 */
export function missingModules(config: HubJson, registry: Registry): string[] {
  const out: string[] = [];
  for (const m of config.modules) {
    if (!m.hub?.entry) continue;
    const hub = registry[m.id];
    if (!hub) out.push(m.id);
    else if (hub.id !== m.id) out.push(`${m.id} (its hub part says id '${hub.id}')`);
  }
  return out;
}
