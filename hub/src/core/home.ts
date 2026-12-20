/**
 * Home (T-035, D-031): what the signed-in person was watching, what's next
 * for them, and what came into the library lately, from Jellyfin as that
 * person (their user id from the session; Jellyfin applies their rights).
 *
 * Jellyfin 10.11 endpoints, checked against the pinned 10.11.11:
 * GET /UserItems/Resume, /Shows/NextUp and /Items/Latest (an array, not
 * { Items }). The hub's key is used (JELLYFIN_API_KEY, D-024), as for the library.
 */
import type { Panel } from "./module";
import { jellyfinGet, isJellyfinId, MediaError, type MediaEnv, type MediaKind } from "./media";

/** Each list is small: Home is a glance, the library panels hold the rest. */
export const HOME_LIMIT = 12;

export interface HomeCard {
  /** "jf:<id>". */
  key: string;
  jellyfinId: string;
  kind: "movie" | "episode" | "series";
  /** A film's name, or the show's for an episode or season. */
  title: string;
  /** "S2 · E5 · Name", "Season 2", or a film's year. */
  subtitle: string | null;
  poster: string | null;
  /** How far in, 1–99; null when not started. */
  percent: number | null;
  /** The hub's details page, when the title's TMDB id is known. */
  detailUrl: string | null;
}

export interface HomeData {
  resume: HomeCard[];
  nextUp: HomeCard[];
  latest: HomeCard[];
}

interface JfHomeItem {
  Id?: unknown;
  Name?: unknown;
  Type?: unknown;
  ProductionYear?: unknown;
  ProviderIds?: Record<string, unknown>;
  ImageTags?: Record<string, unknown>;
  SeriesId?: unknown;
  SeriesName?: unknown;
  SeriesPrimaryImageTag?: unknown;
  ParentIndexNumber?: unknown;
  IndexNumber?: unknown;
  UserData?: { PlayedPercentage?: unknown };
}

const text = (v: unknown): string | null => (typeof v === "string" && v.trim() ? v.trim() : null);
const num = (v: unknown): number | null => (typeof v === "number" && Number.isInteger(v) && v >= 0 ? v : null);
const jfId = (v: unknown): string | null => (typeof v === "string" && isJellyfinId(v) ? v : null);
const tmdbOf = (item: { ProviderIds?: Record<string, unknown> } | undefined): number | null => {
  const raw = item?.ProviderIds?.Tmdb ?? item?.ProviderIds?.tmdb;
  const n = typeof raw === "number" ? raw : typeof raw === "string" && /^\d{1,9}$/.test(raw) ? Number(raw) : NaN;
  return Number.isInteger(n) && n > 0 ? n : null;
};
const poster = (id: string) => `/api/img/jellyfin/${id}?maxWidth=300`;

/** Jellyfin's played percentage as 1–99, or null (not started, or done). */
export function progress(item: JfHomeItem): number | null {
  const p = item.UserData?.PlayedPercentage;
  if (typeof p !== "number" || !Number.isFinite(p)) return null;
  const r = Math.round(p);
  return r <= 0 ? null : Math.min(99, r);
}

/** The episode line: "S2 · E5 · Name"; parts that are missing are left out. */
export function episodeLine(item: JfHomeItem): string | null {
  const s = num(item.ParentIndexNumber), e = num(item.IndexNumber);
  const parts = [s !== null ? `S${s}` : null, e !== null ? `E${e}` : null, text(item.Name)].filter(Boolean);
  return parts.length ? parts.join(" · ") : null;
}

/**
 * One Jellyfin item as a Home card. `seriesTmdb`: a show's TMDB id by its
 * Jellyfin id, for episodes and seasons (they don't carry the show's). Null
 * for anything without a usable id or name, or of a kind that's off.
 */
export function homeCard(item: JfHomeItem, kinds: MediaKind[], seriesTmdb: Map<string, number> = new Map()): HomeCard | null {
  const id = jfId(item.Id);
  if (!id) return null;
  const type = item.Type;
  if (type === "Movie") {
    if (!kinds.includes("movies")) return null;
    const title = text(item.Name);
    if (!title) return null;
    const tmdb = tmdbOf(item);
    const year = num(item.ProductionYear);
    return {
      key: `jf:${id}`, jellyfinId: id, kind: "movie", title,
      subtitle: year ? String(year) : null,
      poster: typeof item.ImageTags?.Primary === "string" ? poster(id) : null,
      percent: progress(item),
      detailUrl: tmdb ? `/details/movie/${tmdb}` : null,
    };
  }
  if (!kinds.includes("series")) return null;
  if (type === "Series") {
    const title = text(item.Name);
    if (!title) return null;
    const tmdb = tmdbOf(item);
    return {
      key: `jf:${id}`, jellyfinId: id, kind: "series", title, subtitle: null,
      poster: typeof item.ImageTags?.Primary === "string" ? poster(id) : null,
      percent: null,
      detailUrl: tmdb ? `/details/tv/${tmdb}` : null,
    };
  }
  if (type === "Episode" || type === "Season") {
    const series = jfId(item.SeriesId);
    const title = text(item.SeriesName) ?? text(item.Name);
    if (!title) return null;
    const tmdb = series ? seriesTmdb.get(series) ?? null : null;
    return {
      key: `jf:${id}`, jellyfinId: id, kind: "episode", title,
      subtitle: type === "Episode" ? episodeLine(item) : text(item.Name),
      // The show's poster reads better in a row than an episode still.
      poster: series && typeof item.SeriesPrimaryImageTag === "string" ? poster(series) : null,
      percent: type === "Episode" ? progress(item) : null,
      detailUrl: tmdb ? `/details/tv/${tmdb}` : null,
    };
  }
  return null;
}

function list(data: unknown): JfHomeItem[] {
  if (Array.isArray(data)) return data as JfHomeItem[];
  const items = (data as { Items?: unknown } | null)?.Items;
  return Array.isArray(items) ? (items as JfHomeItem[]) : [];
}

const COMMON = {
  limit: String(HOME_LIMIT),
  fields: "ProviderIds",
  enableUserData: "true",
  enableImageTypes: "Primary",
  imageTypeLimit: "1",
};

/**
 * Home's three Jellyfin lists for one person, fetched together. A list that
 * fails comes back empty unless all three fail: then the error is thrown,
 * so Home says once that Jellyfin can't be reached.
 */
export async function homeData(env: MediaEnv, userId: string, kinds: MediaKind[]): Promise<HomeData> {
  const types = [kinds.includes("movies") ? "Movie" : null, kinds.includes("series") ? "Episode" : null].filter(Boolean).join(",");
  if (!types) return { resume: [], nextUp: [], latest: [] };
  const series = kinds.includes("series");
  const calls = await Promise.allSettled([
    jellyfinGet(env, "/UserItems/Resume", { ...COMMON, userId, mediaTypes: "Video", includeItemTypes: types }),
    // Next up is for shows only: with series off it isn't asked at all.
    series
      ? jellyfinGet(env, "/Shows/NextUp", { ...COMMON, userId, enableResumable: "false", enableRewatching: "false" })
      : null,
    jellyfinGet(env, "/Items/Latest", { ...COMMON, userId, includeItemTypes: types, groupItems: "true" }),
  ]);
  const asked = calls.filter((_, i) => i !== 1 || series);
  if (asked.every((c) => c.status === "rejected")) throw (asked[0] as PromiseRejectedResult).reason;
  const [resume, nextUp, latest] = calls.map((c) => (c.status === "fulfilled" ? list(c.value) : []));

  // Episodes and seasons don't carry their show's TMDB id: ask for the shows once.
  const shows = new Set<string>();
  for (const item of series ? [...resume, ...nextUp, ...latest] : []) {
    const s = jfId(item.SeriesId);
    if (s && (item.Type === "Episode" || item.Type === "Season")) shows.add(s);
  }
  const seriesTmdb = new Map<string, number>();
  if (shows.size) {
    try {
      const found = list(await jellyfinGet(env, "/Items", { userId, ids: [...shows].join(","), fields: "ProviderIds", enableImages: "false" }));
      for (const show of found) {
        const id = jfId(show.Id), tmdb = tmdbOf(show);
        if (id && tmdb) seriesTmdb.set(id, tmdb);
      }
    } catch (err) {
      if (!(err instanceof MediaError)) throw err;   // cards just link to Jellyfin instead
    }
  }
  const cards = (items: JfHomeItem[]) => {
    const seen = new Set<string>();
    return items
      .map((i) => homeCard(i, kinds, seriesTmdb))
      .filter((c): c is HomeCard => c !== null && !seen.has(c.key) && !!seen.add(c.key));
  };
  return { resume: cards(resume), nextUp: cards(nextUp), latest: cards(latest) };
}

/** The core's Home sections (D-031); modules add theirs with `HubModule.home`. */
export const HOME_PANELS: Panel[] = [
  { id: "resume", title: "Continue watching", wide: true, render: ({ media }) => media.home("resume") },
  { id: "next-up", title: "Next up", wide: true, render: ({ media }) => media.home("nextUp") },
  { id: "latest", title: "Recently added", wide: true, render: ({ media }) => media.home("latest") },
];

export const HOME_ID = "home";
