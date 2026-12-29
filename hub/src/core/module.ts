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

/** A media library the hub knows how to show (T-024; Clarence's /api/library/[kind]). */
export type MediaKind = "series" | "movies" | "anime";

/**
 * Media views the hub draws for a panel, for the signed-in person (T-024).
 * The hub owns the Jellyfin, Sonarr and Radarr calls and their keys, so a
 * module's panel only says which library it shows.
 */
export interface MediaViews {
  /** Everything in the person's Jellyfin library of this kind, as posters. */
  library(kind: MediaKind): Promise<ReactNode>;
  /** A search box; with a query (`?q=`), Sonarr's or Radarr's lookup results (anime: Sonarr's, anime only). */
  search(kind: MediaKind): Promise<ReactNode>;
  /** What Sonarr and Radarr are downloading now (T-025). */
  downloads(): Promise<ReactNode>;
  /** Downloads that are stuck, or finished but not taken in, and why (T-059). */
  stuck(): Promise<ReactNode>;
  /** What was asked for but not found yet, and whether searching works (T-040). */
  looking(): Promise<ReactNode>;
  /** What came into the library lately (T-025). */
  arrivals(): Promise<ReactNode>;
  /**
   * Home (T-035): one of the person's Jellyfin lists as a row of cards.
   * Null when the list is empty, so Home leaves the section out.
   */
  home(list: HomeList): Promise<ReactNode | null>;
  /** Home: the first few downloads, with a link to the rest; and how many are stuck; null when there are none of either. */
  downloadsNow(): Promise<ReactNode | null>;
  /** Home: the person's own latest requests and what became of them; null when they have none. */
  yourRequests(): Promise<ReactNode | null>;
}

/** Home's Jellyfin lists (T-035, D-031). */
export type HomeList = "resume" | "nextUp" | "latest";

export interface PanelProps {
  settings: Settings;
  site: { name: string };
  media: MediaViews;
}

export interface Panel {
  /** Unique within the module. */
  id: string;
  title: string;
  /** Take the deck's whole width (a poster grid), not one column. */
  wide?: boolean;
  /**
   * A React server component. On Home, a section whose render answers null
   * is left out (it has nothing to show); elsewhere a panel always shows.
   */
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
  /**
   * The module's dock icon: a 24×24 line drawing (an <svg> with
   * stroke="currentColor"), so it takes the theme's colours. Without one
   * the dock shows the module name's first letter.
   */
  icon?: ReactNode;
  panels?: Panel[];
  /**
   * Sections the module adds to Home (T-035), after the core's own
   * (Continue watching, Next up, Recently added), in module order.
   */
  home?: Panel[];
  api?: ApiRoute[];
}

export type Registry = Record<string, HubModule>;
