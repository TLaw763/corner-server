/**
 * What Sonarr and Radarr still want but haven't found (T-040): asked for,
 * out already, not in the library and not in the download queue. Also whether
 * they can search at all: after a network problem they pause every indexer
 * for hours, and a request then finds nothing without saying why.
 *
 * Read-only. Sonarr v4 and Radarr search once when something is added and
 * then only watch new releases, so the words here never promise a new search.
 */
import { fillTmdbIds, MediaError, type ArrKind, type MediaEnv, type MediaType } from "./media";
import { arrGet } from "./requests";

export interface Looking {
  key: string;
  type: MediaType;
  tmdbId: number | null;
  title: string;
  /** "3 episodes" for a show; null for a movie. */
  detail: string | null;
  /** ISO time of the latest search for any of it; null: not searched yet. */
  lastSearch: string | null;
  /** A movie that isn't out yet: nothing to find. */
  unreleased: boolean;
}

export interface LookingList {
  items: Looking[];
  /** No search source works right now (all paused after failures, or none set up). */
  noSources: boolean;
}

const PAGE = 1000;
const WANTED = `/api/v3/wanted/missing?page=1&pageSize=${PAGE}&monitored=true`;
/** Room for a big queue: an episode past it would wrongly show as still looked for. */
const QUEUE = `/api/v3/queue?page=1&pageSize=${PAGE}`;

const rows = (data: unknown): Record<string, unknown>[] => {
  const list = Array.isArray(data) ? data : (data as { records?: unknown } | null)?.records;
  return Array.isArray(list) ? list.filter((r): r is Record<string, unknown> => typeof r === "object" && r !== null) : [];
};
const int = (v: unknown): number | null => (typeof v === "number" && Number.isInteger(v) ? v : null);
const words = (v: unknown): string | null => (typeof v === "string" && v.trim() ? v.trim() : null);
const time = (v: unknown): string | null => (typeof v === "string" && !Number.isNaN(Date.parse(v)) ? v : null);

/**
 * From the apps' health list: nothing can be searched. One paused indexer
 * among several is only a warning from IndexerStatusCheck and doesn't count.
 */
export function noSourcesIn(health: unknown): boolean {
  return rows(health).some((h) =>
    h.source === "IndexerSearchCheck"
    || ((h.source === "IndexerStatusCheck" || h.source === "IndexerLongTermStatusCheck") && h.type === "error"));
}

/** Missing episodes gathered per show, leaving out those in the queue. Pure. */
export function lookingShows(missing: unknown, series: unknown, queue: unknown): Looking[] {
  const queued = new Set(rows(queue).map((r) => int(r.episodeId)));
  const shows = new Map(rows(series).map((s) => [int(s.id), s]));
  const found = new Map<number, { episodes: number; lastSearch: string | null }>();
  for (const e of rows(missing)) {
    const show = int(e.seriesId), id = int(e.id);
    if (show === null || (id !== null && queued.has(id))) continue;
    const f = found.get(show) ?? { episodes: 0, lastSearch: null };
    const at = time(e.lastSearchTime);
    f.episodes += 1;
    if (at && (!f.lastSearch || Date.parse(at) > Date.parse(f.lastSearch))) f.lastSearch = at;
    found.set(show, f);
  }
  return [...found].flatMap(([id, f]) => {
    const title = words(shows.get(id)?.title);
    if (!title) return [];
    return [{
      key: `tv:l:${id}`, type: "tv" as const, tmdbId: int(shows.get(id)?.tmdbId) || null, title,
      detail: `${f.episodes} episode${f.episodes === 1 ? "" : "s"}`, lastSearch: f.lastSearch, unreleased: false,
    }];
  });
}

/** Missing movies, leaving out those in the queue. Pure. */
export function lookingMovies(missing: unknown, queue: unknown): Looking[] {
  const queued = new Set(rows(queue).map((r) => int(r.movieId)));
  return rows(missing).flatMap((m) => {
    const id = int(m.id), title = words(m.title);
    if (id === null || !title || queued.has(id)) return [];
    return [{
      key: `movie:l:${id}`, type: "movie" as const, tmdbId: int(m.tmdbId) || null, title,
      detail: null, lastSearch: time(m.lastSearchTime), unreleased: m.isAvailable === false,
    }];
  });
}

/** What one app still wants, and whether it can search. Throws MediaError. */
export async function looking(env: MediaEnv, kind: ArrKind): Promise<LookingList> {
  const [missing, queue, series, health] = await Promise.all([
    arrGet(env, kind, WANTED),
    arrGet(env, kind, QUEUE),
    kind === "series" ? arrGet(env, kind, "/api/v3/series") : null,
    // Not knowing whether it can search only leaves the warning out.
    arrGet(env, kind, "/api/v3/health").catch((err) => {
      if (err instanceof MediaError) return null;
      throw err;
    }),
  ]);
  // Only the shows with something missing, with the TMDB ids Sonarr lacks (T-058).
  const wanted = new Set(rows(missing).map((e) => int(e.seriesId)));
  const shows = await fillTmdbIds(env, rows(series).filter((s) => wanted.has(int(s.id))));
  return {
    items: kind === "series" ? lookingShows(missing, shows, queue) : lookingMovies(missing, queue),
    noSources: noSourcesIn(health),
  };
}

export interface AllLooking extends LookingList {
  /** Plain words per app that couldn't be asked. */
  problems: string[];
}

/** Across the media kinds that are on, by title. `noSources`: for any app that wants something. */
export async function allLooking(env: MediaEnv, kinds: ArrKind[], explain: (err: unknown) => string): Promise<AllLooking> {
  const out: AllLooking = { items: [], noSources: false, problems: [] };
  await Promise.all(kinds.map(async (kind) => {
    try {
      const l = await looking(env, kind);
      out.items.push(...l.items);
      if (l.noSources && l.items.some((i) => !i.unreleased)) out.noSources = true;
    } catch (err) {
      out.problems.push(explain(err));
    }
  }));
  out.items.sort((a, b) => a.title.localeCompare(b.title));
  return out;
}

/** "just now", "12 min ago", "3 h ago", "2 days ago". */
export function ago(iso: string, now = Date.now()): string {
  const mins = Math.floor((now - Date.parse(iso)) / 60_000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins} min ago`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours} h ago`;
  const days = Math.floor(hours / 24);
  return `${days} day${days === 1 ? "" : "s"} ago`;
}

/** One title's state in plain words. */
export function lookingLine(l: Looking, now = Date.now()): string {
  if (l.unreleased) return "Not out yet";
  if (!l.lastSearch) return "Not searched for yet";
  return `Nothing suitable found yet · last searched ${ago(l.lastSearch, now)}`;
}

export const NO_SOURCES = "Searching isn't working right now: every search source is paused or switched off, so new requests can't find anything. An admin can check Prowlarr (Indexers, then Test All) and then search again.";
