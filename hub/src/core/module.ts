/**
 * What a built-in module's hub part exports (ADR-0003 §1, `[hub] mode = "builtin"`).
 *
 * Module code imports only *types* from "@corner/hub", so nothing from the hub
 * is bundled through that path; JSX resolves react from the workspace root.
 *
 *   import type { HubModule } from "@corner/hub";
 *   const mod: HubModule = { id: "tv-samsung", panels: [...], api: [...] };
 *   export default mod;
 */
import type { ReactNode } from "react";

/** Settings of one module as `corner render` wrote them to hub.json (no secrets). */
export type Settings = Record<string, unknown>;

export interface PanelProps {
  settings: Settings;
  site: { name: string };
}

export interface Panel {
  /** Unique within the module. */
  id: string;
  title: string;
  /** A React server component. */
  render: (props: PanelProps) => ReactNode | Promise<ReactNode>;
}

export type Method = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

export interface ApiContext {
  settings: Settings;
  /** Path segments after /api/m/<module>/, e.g. ["items", "42"]. */
  path: string[];
  /** Values of ":name" segments in the route path. */
  params: Record<string, string>;
}

export interface ApiRoute {
  method: Method;
  /** Relative to /api/m/<module>/, segments joined by "/", ":name" matches one segment. */
  path: string;
  handler: (request: Request, context: ApiContext) => Response | Promise<Response>;
}

export interface HubModule {
  /** Must equal the module's id in module.toml. */
  id: string;
  panels?: Panel[];
  api?: ApiRoute[];
}

export type Registry = Record<string, HubModule>;
