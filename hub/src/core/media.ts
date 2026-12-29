/**
 * Media for the series and movies panels (T-024): the person's Jellyfin
 * library, Sonarr and Radarr lookups for search, and details by TMDB id.
 *
 * Keys come from the hub's env (core/compose.yml), never from hub.json:
 * JELLYFIN_API_KEY (D-024, made by `corner logins set jellyfin`),
 * SONARR_API_KEY and RADARR_API_KEY (made by `corner up`), and SEERR_API_KEY
 * for requests (T-025, ./requests.ts). Browsers never
 * call Jellyfin or the *arrs: library posters go through /api/img/jellyfin.
 */
import type { MediaKind } from "./module";
import { jellyfinUrl } from "./jellyfin";

export type { MediaKind };
export type MediaType = "tv" | "movie";

/** The kinds with an app of their own (Sonarr, Radarr): queues, history, requests. */
export type ArrKind = Exclude<MediaKind, "anime">;
export const KINDS: ArrKind[] = ["series", "movies"];
export const TYPE_OF: Record<MediaKind, MediaType> = { series: "tv", movies: "movie", anime: "tv" };
export const KIND_OF: Record<MediaType, ArrKind> = { tv: "series", movie: "movies" };

export const MEDIA_TIMEOUT_MS = 10_000;
/** A home library is hundreds of items; this only stops a runaway page. */
export const LIBRARY_LIMIT = 2000;
export const SEARCH_LIMIT = 20;

export interface MediaCard {
  /** "tv:95396", or "jf:<id>" for a library item with no TMDB id. */
  key: string;
  type: MediaType;
  tmdbId: number | null;
  jellyfinId: string | null;
  title: string;
  year: number | null;
  /** A hub path (/api/img/jellyfin/…) or an https URL from TMDB/TheTVDB. */
  poster: string | null;
  inLibrary: boolean;
  /** /details/<type>/<tmdbId>, when there is a TMDB id. */
  detailUrl: string | null;
  /** A show without a TMDB id (T-058): Sonarr has it already, Seerr has no id for it either, or Seerr couldn't be asked. */
  noId?: "added" | "none" | "unasked";
}

export interface MediaDetails extends MediaCard {
  overview: string | null;
  /** Minutes: a movie's length, or a typical episode's. */
  runtime: number | null;
  /** TV: seasons, not counting specials. */
  seasons: number | null;
  /** TV network or film studio. */
  by: string | null;
  genres: string[];
  status: string | null;
  /** A show that belongs under Anime (T-026). */
  anime: boolean;
}

export class MediaError extends Error {
  constructor(
    readonly code: "no_key" | "unreachable" | "bad_response",
    readonly service: "Jellyfin" | "Sonarr" | "Radarr" | "Seerr",
  ) {
    super(code === "no_key" ? `${service} has no API key for the hub` : `${service} ${code === "unreachable" ? "can't be reached" : "gave an unexpected answer"}`);
  }
}

type Fetch = typeof fetch;
interface Service { base: string; key: string }
export interface MediaEnv {
  fetchImpl: Fetch;
  jellyfin: Service;
  sonarr: Service;
  radarr: Service;
  seerr: Service;
  timeoutMs?: number;
}

const trim = (url: string) => url.replace(/\/+$/, "");

export function mediaEnv(env: Record<string, string | undefined> = process.env, fetchImpl: Fetch = fetch): MediaEnv {
  return {
    fetchImpl,
    jellyfin: { base: jellyfinUrl(), key: env.JELLYFIN_API_KEY || "" },
    sonarr: { base: trim(env.SONARR_URL || "http://sonarr:8989"), key: env.SONARR_API_KEY || "" },
    radarr: { base: trim(env.RADARR_URL || "http://radarr:7878"), key: env.RADARR_API_KEY || "" },
    seerr: { base: trim(env.SEERR_URL || "http://seerr:5055"), key: env.SEERR_API_KEY || "" },
  };
}

/** The kinds with their own app whose module is turned on in hub.json. */
export function kindsOn(moduleIds: string[]): ArrKind[] {
  return KINDS.filter((k) => moduleIds.includes(k));
}

/** The libraries to show: those, and anime (T-026), which is Sonarr's too. */
export function librariesOn(moduleIds: string[]): MediaKind[] {
  const on: MediaKind[] = kindsOn(moduleIds);
  return moduleIds.includes("anime") && on.includes("series") ? [...on, "anime"] : on;
}

/** The anime module's folder, as Jellyfin sees it (modules/anime). */
const ANIME_FOLDER = "/data/media/anime/";
const isAnimeItem = (item: JfItem) => typeof item.Path === "string" && item.Path.startsWith(ANIME_FOLDER);

/** A show Sonarr's lookup (TheTVDB) calls anime, or Japanese animation. */
export function isAnime(item: ArrItem): boolean {
  const genres = Array.isArray(item.genres) ? item.genres : [];
  return genres.includes("Anime")
    || (genres.includes("Animation") && (item.originalLanguage as { name?: unknown } | undefined)?.name === "Japanese");
}

/** JSON from a service; `missingIsNull`: a 404 answers null (an id it doesn't know). */
async function getJson(env: MediaEnv, service: MediaError["service"], url: string, headers: Record<string, string>, missingIsNull = false): Promise<unknown> {
  // The timeout covers the answer's body too: a stalled body must not hang a page.
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), env.timeoutMs ?? MEDIA_TIMEOUT_MS);
  try {
    let res: Response;
    try {
      res = await env.fetchImpl(url, { headers: { accept: "application/json", ...headers }, cache: "no-store", redirect: "manual", signal: controller.signal });
    } catch {
      throw new MediaError("unreachable", service);
    }
    if (res.status === 401 || res.status === 403) throw new MediaError("no_key", service);
    if (res.status === 404 && missingIsNull) return null;
    if (!res.ok) throw new MediaError("bad_response", service);
    try {
      return await res.json();
    } catch {
      throw new MediaError(controller.signal.aborted ? "unreachable" : "bad_response", service);
    }
  } finally {
    clearTimeout(timer);
  }
}

// ---------- Jellyfin ----------

interface JfItem {
  Id?: unknown;
  Name?: unknown;
  ProductionYear?: unknown;
  Path?: unknown;
  ProviderIds?: Record<string, unknown>;
  ImageTags?: Record<string, unknown>;
}

async function jellyfin(env: MediaEnv, path: string, params: Record<string, string>): Promise<unknown> {
  if (!env.jellyfin.key) throw new MediaError("no_key", "Jellyfin");
  const qs = new URLSearchParams(params).toString();
  return getJson(env, "Jellyfin", `${env.jellyfin.base}${path}?${qs}`, { authorization: `MediaBrowser Token="${env.jellyfin.key}"` });
}

/** A Jellyfin GET with the hub's key, for other core parts (Home, T-035). */
export const jellyfinGet = jellyfin;

/** Jellyfin ids are 32 hex digits; anything else never reaches a URL. */
export function isJellyfinId(id: string): boolean {
  return /^[0-9a-f]{32}$/i.test(id);
}

const toInt = (v: unknown): number | null => {
  const n = typeof v === "number" ? v : typeof v === "string" && /^\d{1,9}$/.test(v) ? Number(v) : NaN;
  return Number.isInteger(n) && n > 0 ? n : null;
};
const toText = (v: unknown): string | null => (typeof v === "string" && v.trim() ? v.trim() : null);

/** A library item as a card; null for an item without a usable id or name. */
export function cardFromJellyfin(item: JfItem, type: MediaType): MediaCard | null {
  const id = typeof item.Id === "string" && isJellyfinId(item.Id) ? item.Id : null;
  const title = toText(item.Name);
  if (!id || !title) return null;
  const providers = item.ProviderIds ?? {};
  const tmdbId = toInt(providers.Tmdb ?? providers.tmdb);
  return {
    key: tmdbId ? `${type}:${tmdbId}` : `jf:${id}`,
    type,
    tmdbId,
    jellyfinId: id,
    title,
    year: toInt(item.ProductionYear),
    poster: item.ImageTags && typeof item.ImageTags.Primary === "string" ? `/api/img/jellyfin/${id}?maxWidth=300` : null,
    inLibrary: true,
    detailUrl: tmdbId ? `/details/${type}/${tmdbId}` : null,
  };
}

function items(data: unknown): JfItem[] {
  const list = (data as { Items?: unknown })?.Items;
  return Array.isArray(list) ? (list as JfItem[]) : [];
}

async function libraryItems(env: MediaEnv, userId: string, kind: MediaKind): Promise<JfItem[]> {
  const type = TYPE_OF[kind];
  const data = await jellyfin(env, "/Items", {
    userId,
    IncludeItemTypes: type === "tv" ? "Series" : "Movie",
    Recursive: "true",
    SortBy: "SortName",
    SortOrder: "Ascending",
    Fields: "ProviderIds,Path",
    EnableImageTypes: "Primary",
    ImageTypeLimit: "1",
    Limit: String(LIBRARY_LIMIT),
  });
  return items(data);
}

/**
 * The person's library of one kind, by name. Jellyfin applies their access
 * rights. `animeApart`: the anime module is on, so Shows leaves its folder out.
 */
export async function library(env: MediaEnv, userId: string, kind: MediaKind, animeApart = false): Promise<MediaCard[]> {
  const type = TYPE_OF[kind];
  const found = (await libraryItems(env, userId, kind))
    .filter((i) => (kind === "anime" ? isAnimeItem(i) : !(animeApart && kind === "series" && isAnimeItem(i))));
  return found.map((i) => cardFromJellyfin(i, type)).filter((c): c is MediaCard => c !== null);
}

/** Where things are in the person's library: "tmdb:<id>" and "tvdb:<id>" → Jellyfin id. */
export type LibraryIndex = Map<string, string>;

export async function libraryIndex(env: MediaEnv, userId: string, kind: MediaKind): Promise<LibraryIndex> {
  const index: LibraryIndex = new Map();
  for (const item of await libraryItems(env, userId, kind)) {
    if (typeof item.Id !== "string" || !isJellyfinId(item.Id)) continue;
    const providers = item.ProviderIds ?? {};
    const tmdb = toInt(providers.Tmdb ?? providers.tmdb);
    const tvdb = toInt(providers.Tvdb ?? providers.tvdb);
    if (tmdb) index.set(`tmdb:${tmdb}`, item.Id);
    if (tvdb) index.set(`tvdb:${tvdb}`, item.Id);
  }
  return index;
}

// ---------- Sonarr / Radarr ----------

interface ArrImage { coverType?: unknown; remoteUrl?: unknown }
interface ArrItem {
  /** Only when Sonarr or Radarr has it already. */
  id?: unknown;
  title?: unknown;
  year?: unknown;
  tmdbId?: unknown;
  tvdbId?: unknown;
  remotePoster?: unknown;
  images?: ArrImage[];
  overview?: unknown;
  runtime?: unknown;
  network?: unknown;
  studio?: unknown;
  genres?: unknown;
  originalLanguage?: unknown;
  status?: unknown;
  seasons?: { seasonNumber?: unknown }[];
}

function arr(env: MediaEnv, kind: MediaKind, path: string, params: Record<string, string>, missingIsNull = false): Promise<unknown> {
  const [service, conf] = kind !== "movies" ? (["Sonarr", env.sonarr] as const) : (["Radarr", env.radarr] as const);
  if (!conf.key) throw new MediaError("no_key", service);
  return getJson(env, service, `${conf.base}${path}?${new URLSearchParams(params)}`, { "x-api-key": conf.key }, missingIsNull);
}

/**
 * A poster the browser may load: https from TMDB or TheTVDB only. TMDB's
 * "original" size is several MB, so ask for a card-sized one.
 */
export function posterUrl(item: ArrItem): string | null {
  const fromImages = (item.images ?? []).find((i) => i?.coverType === "poster")?.remoteUrl;
  for (const candidate of [item.remotePoster, fromImages]) {
    if (typeof candidate !== "string") continue;
    let url: URL;
    try {
      url = new URL(candidate);
    } catch {
      continue;
    }
    if (url.protocol !== "https:") continue;
    if (url.hostname === "image.tmdb.org") return url.href.replace("/t/p/original/", "/t/p/w342/");
    if (url.hostname === "artworks.thetvdb.com") return url.href;
  }
  return null;
}

/**
 * Sonarr is keyed on TheTVDB and doesn't always know a show's TMDB id, so
 * shows are matched on either. Details pages and requests go by TMDB id:
 * search() asks Seerr for a missing one (completeCard, T-058). A show
 * without any can still be marked and played.
 */
export function cardFromArr(item: ArrItem, kind: MediaKind, index: LibraryIndex): MediaCard | null {
  const type = TYPE_OF[kind];
  const title = toText(item.title);
  if (!title) return null;
  const tmdbId = toInt(item.tmdbId);
  const tvdbId = kind !== "movies" ? toInt(item.tvdbId) : null;
  const jellyfinId = (tmdbId ? index.get(`tmdb:${tmdbId}`) : undefined) ?? (tvdbId ? index.get(`tvdb:${tvdbId}`) : undefined) ?? null;
  const year = toInt(item.year);
  return {
    key: tmdbId ? `${type}:${tmdbId}` : tvdbId ? `${type}:tvdb:${tvdbId}` : `${type}:t:${title}:${year ?? ""}`,
    type,
    tmdbId,
    jellyfinId,
    title,
    year,
    poster: posterUrl(item),
    inLibrary: jellyfinId !== null,
    detailUrl: tmdbId ? `/details/${type}/${tmdbId}` : null,
  };
}

// ---------- shows Sonarr has no TMDB id for (T-058) ----------

/** An id Seerr found holds for a day; "none" is asked again after an hour, as TMDB gets edited. */
const ID_FOUND_MS = 24 * 3600_000;
const ID_NONE_MS = 3600_000;
/** After a failure, so a slow Seerr doesn't hold up every page. */
const ID_FAILED_MS = 30_000;
const ID_CACHE_MAX = 2000;
/** Shorter than other calls: a page can do without these ids. */
const ID_TIMEOUT_MS = 4_000;

interface KnownId { until: number; id: Promise<number | null> }
/** Per fetch, so tests don't share answers; the running hub has one. */
const knownIds = new WeakMap<Fetch, Map<string, KnownId>>();

/** One question to Seerr per id, also while it's still being answered. */
function rememberId(env: MediaEnv, key: string, ask: () => Promise<number | null>): Promise<number | null> {
  let known = knownIds.get(env.fetchImpl);
  if (!known) knownIds.set(env.fetchImpl, (known = new Map()));
  const had = known.get(key);
  if (had && had.until > Date.now()) return had.id;
  known.delete(key);
  if (known.size >= ID_CACHE_MAX) known.delete(known.keys().next().value!);
  const entry: KnownId = { until: Infinity, id: ask() };
  known.set(key, entry);
  entry.id.then(
    (id) => { entry.until = Date.now() + (id === null ? ID_NONE_MS : ID_FOUND_MS); },
    () => { entry.until = Date.now() + ID_FAILED_MS; },
  );
  return entry.id;
}

function askSeerr(env: MediaEnv, path: string, missingIsNull = false): Promise<unknown> {
  if (!env.seerr.key) throw new MediaError("no_key", "Seerr");
  const timeoutMs = Math.min(env.timeoutMs ?? ID_TIMEOUT_MS, ID_TIMEOUT_MS);
  return getJson({ ...env, timeoutMs }, "Seerr", `${env.seerr.base}/api/v1${path}`, { "x-api-key": env.seerr.key }, missingIsNull);
}

/** A show's TMDB id by its TheTVDB id, from Seerr; null when TMDB has no such show. Throws MediaError. */
export function tmdbIdOfShow(env: MediaEnv, tvdbId: number): Promise<number | null> {
  return rememberId(env, `tvdb:${tvdbId}`, async () => {
    const results = ((await askSeerr(env, `/search?query=${encodeURIComponent(`tvdb:${tvdbId}`)}`)) as { results?: unknown } | null)?.results;
    if (!Array.isArray(results)) throw new MediaError("bad_response", "Seerr");
    return toInt(results.find((r) => r?.mediaType === "tv")?.id);
  });
}

/**
 * The other way round; null too without a Seerr key (no downloads module).
 * Seerr answers the same 500 for an id TMDB doesn't have and for TMDB being
 * down, so that is an error: a real show must not read as "doesn't exist".
 */
export async function tvdbIdOfShow(env: MediaEnv, tmdbId: number): Promise<number | null> {
  if (!env.seerr.key) return null;
  return rememberId(env, `tmdb:${tmdbId}`, async () => {
    const show = (await askSeerr(env, `/tv/${tmdbId}`, true)) as { externalIds?: { tvdbId?: unknown } } | null;
    return toInt(show?.externalIds?.tvdbId);
  });
}

/** Shows as Sonarr gives them (its 0 means "no TMDB id"), with the ids Seerr can add. The rest stay as they are. */
export function fillTmdbIds<T extends { tmdbId?: unknown; tvdbId?: unknown }>(env: MediaEnv, shows: T[]): Promise<T[]> {
  return Promise.all(shows.map(async (show) => {
    const tvdbId = toInt(show.tvdbId);
    if (toInt(show.tmdbId) || !tvdbId) return show;
    const tmdbId = await tmdbIdOfShow(env, tvdbId).catch(() => null);
    return tmdbId ? { ...show, tmdbId } : show;
  }));
}

/** A search result without a TMDB id: with the one Seerr finds, or why there is none. */
async function completeCard(env: MediaEnv, item: ArrItem, card: MediaCard, kind: MediaKind, index: LibraryIndex): Promise<MediaCard> {
  if (card.type !== "tv" || card.tmdbId) return card;
  const without = (why: "none" | "unasked"): MediaCard => ({ ...card, noId: toInt(item.id) ? "added" : why });
  const tvdbId = toInt(item.tvdbId);
  if (!tvdbId) return without("none");
  try {
    const tmdbId = await tmdbIdOfShow(env, tvdbId);
    return (tmdbId && cardFromArr({ ...item, tmdbId }, kind, index)) || without("none");
  } catch (err) {
    if (!(err instanceof MediaError)) throw err;
    return without("unasked");
  }
}

function lookupPath(kind: MediaKind): string {
  return kind !== "movies" ? "/api/v3/series/lookup" : "/api/v3/movie/lookup";
}

/** Sonarr's or Radarr's lookup for a search term, marked where it's in the person's library. */
export async function search(env: MediaEnv, userId: string, kind: MediaKind, term: string): Promise<MediaCard[]> {
  const q = term.trim().slice(0, 100);
  if (!q) return [];
  const [found, index] = await Promise.all([
    arr(env, kind, lookupPath(kind), { term: q }),
    // Search still works when Jellyfin can't say what's in the library.
    libraryIndex(env, userId, kind).catch((): LibraryIndex => new Map()),
  ]);
  const list = (Array.isArray(found) ? (found as ArrItem[]) : []).filter((i) => kind !== "anime" || isAnime(i));
  const seen = new Set<string>();
  const picked: { item: ArrItem; card: MediaCard }[] = [];
  for (const item of list) {
    const card = cardFromArr(item, kind, index);
    if (!card || seen.has(card.key)) continue;
    seen.add(card.key);
    picked.push({ item, card });
    if (picked.length >= SEARCH_LIMIT) break;
  }
  const cards = await Promise.all(picked.map(({ item, card }) => completeCard(env, item, card, kind, index)));
  // TheTVDB can have two entries where TMDB has one show: list both, each under its own key.
  return cards.map((card, i) => {
    const before = picked[i].card.key;
    if (card.key === before) return card;
    if (seen.has(card.key)) return { ...card, key: before };
    seen.add(card.key);
    return card;
  });
}

/** A show Sonarr can't find by its TMDB id, found by the TheTVDB id Seerr gives for it (T-058). */
async function showByTvdb(env: MediaEnv, tmdbId: number): Promise<ArrItem | null> {
  const tvdbId = await tvdbIdOfShow(env, tmdbId);
  if (!tvdbId) return null;
  const found = await arr(env, "series", lookupPath("series"), { term: `tvdb:${tvdbId}` });
  const show = Array.isArray(found) ? (found as ArrItem[]).find((i) => toInt(i?.tvdbId) === tvdbId) : null;
  return show ? { ...show, tmdbId } : null;
}

/** Details by TMDB id: Sonarr's or Radarr's lookup, plus where it is in Jellyfin. Null if unknown. */
export async function details(env: MediaEnv, userId: string, type: MediaType, tmdbId: number): Promise<MediaDetails | null> {
  const kind = KIND_OF[type];
  const [found, index] = await Promise.all([
    kind === "series"
      ? arr(env, kind, lookupPath(kind), { term: `tmdb:${tmdbId}` })
      // Radarr answers 404 for a TMDB id it doesn't know.
      : arr(env, kind, "/api/v3/movie/lookup/tmdb", { tmdbId: String(tmdbId) }, true),
    libraryIndex(env, userId, kind).catch((): LibraryIndex => new Map()),
  ]);
  // Sonarr answers a list; Radarr's tmdb lookup one movie.
  let item = (Array.isArray(found) ? found.find((i: ArrItem) => toInt(i?.tmdbId) === tmdbId) : found) as ArrItem | null | undefined;
  if (!item && kind === "series") item = await showByTvdb(env, tmdbId);
  if (!item || typeof item !== "object" || toInt(item.tmdbId) !== tmdbId) return null;
  const card = cardFromArr(item, kind, index);
  if (!card) return null;
  const seasons = Array.isArray(item.seasons) ? item.seasons.filter((s) => toInt(s?.seasonNumber) !== null).length : null;
  return {
    ...card,
    poster: card.jellyfinId ? `/api/img/jellyfin/${card.jellyfinId}?maxWidth=480` : posterUrl(item),
    overview: toText(item.overview),
    runtime: toInt(item.runtime),
    seasons: type === "tv" ? seasons : null,
    by: toText(type === "tv" ? item.network : item.studio),
    genres: Array.isArray(item.genres) ? item.genres.filter((g): g is string => typeof g === "string").slice(0, 6) : [],
    status: toText(item.status),
    anime: type === "tv" && isAnime(item),
  };
}

/** Plain words for a failure, for a panel or an API answer. */
export function explain(err: unknown): string {
  if (err instanceof MediaError) {
    if (err.code === "no_key" && err.service === "Jellyfin") {
      return "The hub has no Jellyfin key yet. On the server: corner logins set jellyfin, then corner up.";
    }
    if (err.code === "no_key" && err.service === "Seerr") {
      return "Requests aren't set up yet. On the server: corner logins set seerr, then corner up.";
    }
    if (err.code === "no_key") return `The hub has no working ${err.service} key. On the server: corner up.`;
    return `${err.service} ${err.code === "unreachable" ? "isn't answering right now" : "gave an answer the hub didn't understand"}.`;
  }
  return "Something went wrong.";
}
