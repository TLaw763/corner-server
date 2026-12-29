/**
 * Requests and downloads (T-025 C): asking Seerr for a show or movie as the
 * signed-in person, what's become of it, and what Sonarr and Radarr are
 * downloading or have brought in lately.
 *
 * Seerr's key comes from the hub's env (SEERR_API_KEY, made by `corner up`,
 * core/compose.yml), never hub.json. Requests go to Seerr *as the person*
 * (X-Api-User, their Seerr user found by Jellyfin id), so Seerr's own
 * permissions decide: a Jellyfin admin's request goes straight through,
 * anyone else's waits for an admin (D-030).
 */
import type { User } from "./auth";
import { fillTmdbIds, KIND_OF, MediaError, MEDIA_TIMEOUT_MS, type MediaEnv, type ArrKind, type MediaType } from "./media";

// ---------- statuses ----------

export type StatusKind = "available" | "partly" | "downloading" | "requested" | "waiting" | "declined" | "failed";
export interface MediaStatus {
  kind: StatusKind;
  label: string;
  /** Downloading: 0–100. */
  percent?: number;
}

/** Seerr's media status numbers (server/constants/media). */
export const SEERR = { PENDING: 2, PROCESSING: 3, PARTLY: 4, AVAILABLE: 5 } as const;
/** Seerr's request status numbers (MediaRequestStatus in Seerr v3.5.2). */
export const REQUEST = { PENDING: 1, APPROVED: 2, DECLINED: 3, FAILED: 4, COMPLETED: 5 } as const;
const SEERR_ADMIN = 2;

/**
 * One status from Seerr's media status and, while it downloads, the queue's
 * percentage. Null: nothing asked for yet (or Seerr doesn't know it).
 */
export function statusFrom(seerrStatus: number | null | undefined, percent: number | null | undefined): MediaStatus | null {
  const pct = typeof percent === "number" ? Math.max(0, Math.min(100, Math.round(percent))) : null;
  if ((seerrStatus === SEERR.PROCESSING || seerrStatus === SEERR.PARTLY) && pct !== null) {
    return { kind: "downloading", label: `Downloading ${pct}%`, percent: pct };
  }
  switch (seerrStatus) {
    case SEERR.AVAILABLE: return { kind: "available", label: "Available" };
    case SEERR.PARTLY: return { kind: "partly", label: "Partly available" };
    case SEERR.PROCESSING: return { kind: "requested", label: "Requested" };
    case SEERR.PENDING: return { kind: "waiting", label: "Waiting for approval" };
    default: return null;
  }
}

// ---------- Seerr ----------

/**
 * Why a request didn't go through. `code` is what the hub's pages show
 * (fixed words, OUTCOMES); `message` is Seerr's own, for JSON callers.
 */
export type RefusalCode = "exists" | "forbidden" | "seasons" | "account" | "refused";
export class RequestRefused extends Error {
  constructor(message: string, readonly httpStatus: number, readonly code: RefusalCode = "refused") {
    super(message);
  }
}

/** Fixed words for each outcome the request route sends a page back with (never text from the URL). */
export const OUTCOMES: Record<string, { text: string; ok: boolean }> = {
  requested: { text: "Requested: it's on its way.", ok: true },
  waiting: { text: "Requested. It waits for an admin to approve it.", ok: true },
  exists: { text: "That has already been asked for.", ok: false },
  forbidden: { text: "Your account can't request that. Ask an admin.", ok: false },
  seasons: { text: "Pick at least one season.", ok: false },
  account: { text: "Seerr doesn't know your account yet. Ask the admin to run corner up.", ok: false },
  refused: { text: "Seerr refused the request. An admin can see why in Seerr.", ok: false },
  unavailable: { text: "Requests aren't working right now. An admin can check Seerr.", ok: false },
  "audio-usual": { text: "Requested, but with the usual audio: Seerr didn't take the choice. An admin can change it here once the show is added.", ok: false },
  "audio-changed": { text: "Audio changed. New episodes follow it.", ok: true },
  "audio-searching": { text: "Audio changed. Sonarr is looking for episodes to replace the ones here.", ok: true },
  "audio-missing": { text: "Sonarr doesn't have this show as anime, so its audio wasn't changed.", ok: false },
  "audio-failed": { text: "The audio wasn't changed: Sonarr isn't answering, or its anime profile is gone. On the server: corner up.", ok: false },
  setup: { text: "Requests aren't set up yet. On the server: corner logins set seerr, then corner up.", ok: false },
};

interface SeerrAnswer { status: number; data: unknown }

/** Seerr's API, optionally as one of its users. Throws MediaError for no key / unreachable. */
export async function seerr(env: MediaEnv, method: "GET" | "POST" | "PUT", path: string, body?: unknown, asUser?: number): Promise<SeerrAnswer> {
  if (!env.seerr.key) throw new MediaError("no_key", "Seerr");
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), env.timeoutMs ?? MEDIA_TIMEOUT_MS);
  try {
    const headers: Record<string, string> = { accept: "application/json", "x-api-key": env.seerr.key };
    if (body !== undefined) headers["content-type"] = "application/json";
    if (asUser !== undefined) headers["x-api-user"] = String(asUser);
    let res: Response;
    try {
      res = await env.fetchImpl(`${env.seerr.base}/api/v1${path}`, {
        method, headers, cache: "no-store", redirect: "manual", signal: controller.signal,
        body: body === undefined ? undefined : JSON.stringify(body),
      });
    } catch {
      throw new MediaError("unreachable", "Seerr");
    }
    if (res.status === 401) throw new MediaError("no_key", "Seerr");
    let data: unknown = null;
    try {
      const text = await res.text();
      data = text.trim() ? JSON.parse(text) : null;
    } catch {
      if (controller.signal.aborted) throw new MediaError("unreachable", "Seerr");
      if (res.ok) throw new MediaError("bad_response", "Seerr");
    }
    return { status: res.status, data };
  } finally {
    clearTimeout(timer);
  }
}

const normId = (id: unknown) => (typeof id === "string" ? id.replace(/-/g, "").toLowerCase() : "");
const seerrMessage = (data: unknown) => {
  const m = (data as { message?: unknown } | null)?.message;
  return typeof m === "string" && m.trim() ? m.trim().slice(0, 300) : null;
};

/** The person's Seerr user id by their Jellyfin id, or null if Seerr doesn't know them. Reads only. */
export async function findSeerrUser(env: MediaEnv, user: User): Promise<number | null> {
  const want = normId(user.id);
  if (!want) return null;
  const list = await seerr(env, "GET", "/user?take=1000");
  if (list.status === 403) throw new MediaError("no_key", "Seerr");
  if (list.status !== 200) throw new MediaError("bad_response", "Seerr");
  const results = (list.data as { results?: unknown })?.results;
  const found = Array.isArray(results) ? results.find((u) => normId((u as { jellyfinUserId?: unknown })?.jellyfinUserId) === want) : null;
  const id = (found as { id?: unknown } | null | undefined)?.id;
  return Number.isInteger(id) ? (id as number) : null;
}

/**
 * The person's Seerr user id, by their Jellyfin id. Someone Seerr doesn't
 * know yet (a Jellyfin account made since the last `corner up`) is imported
 * now; a Jellyfin admin gets Seerr admin, as the setup step does (D-030).
 */
export async function seerrUserId(env: MediaEnv, user: User): Promise<number> {
  const want = normId(user.id);
  const known = await findSeerrUser(env, user);
  if (known !== null) return known;

  const made = await seerr(env, "POST", "/user/import-from-jellyfin", { jellyfinUserIds: [user.id] });
  const created = Array.isArray(made.data) ? (made.data as { id?: unknown; jellyfinUserId?: unknown }[]) : [];
  // Only the user made for this Jellyfin id: never act as anyone else.
  const mine = created.find((u) => normId(u.jellyfinUserId) === want);
  if (!mine || !Number.isInteger(mine.id)) {
    throw new RequestRefused("Seerr doesn't know your account yet. Ask the admin to run corner up.", made.status, "account");
  }
  if (user.isAdmin) {
    const set = await seerr(env, "POST", `/user/${mine.id}/settings/permissions`, { permissions: SEERR_ADMIN });
    if (set.status !== 200) throw new MediaError("bad_response", "Seerr");
  }
  return mine.id as number;
}

export interface RequestResult {
  /** Seerr's answer: approved now, or waiting for an admin. */
  status: MediaStatus;
  /** Seerr's own answer: the request it made. */
  made: unknown;
}

/**
 * Ask Seerr for a movie, or for some seasons of a show ("all" or a list),
 * as this person. Seerr decides the rest (server, folder, and the profile
 * unless `profileId` says; it takes that from its admins only, T-039).
 */
export async function requestMedia(env: MediaEnv, user: User, type: MediaType, tmdbId: number, seasons?: number[] | "all", profileId?: number): Promise<RequestResult> {
  const as = await seerrUserId(env, user);
  const body: Record<string, unknown> = { mediaType: type, mediaId: tmdbId };
  if (type === "tv") {
    if (seasons !== "all" && (!seasons || !seasons.length)) throw new RequestRefused("Pick at least one season.", 400, "seasons");
    body.seasons = seasons;
    if (profileId !== undefined) body.profileId = profileId;
  }
  const answer = await seerr(env, "POST", "/request", body, as);
  if (answer.status !== 200 && answer.status !== 201) {
    const code: RefusalCode = answer.status === 409 ? "exists" : answer.status === 403 ? "forbidden" : "refused";
    throw new RequestRefused(seerrMessage(answer.data) ?? `Seerr said no (${answer.status}).`, answer.status, code);
  }
  const status = (answer.data as { status?: unknown })?.status;
  return {
    status: status === REQUEST.PENDING
      ? { kind: "waiting", label: "Waiting for approval" }
      : { kind: "requested", label: "Requested" },
    made: answer.data,
  };
}

export interface SeasonChoice {
  number: number;
  name: string;
  episodes: number | null;
  /** Null: can be requested. */
  status: MediaStatus | null;
}

export interface RequestInfo {
  status: MediaStatus | null;
  /** Shows: each season (no specials), with what's become of it. */
  seasons: SeasonChoice[];
  /** Seerr treats it as anime (TMDB's keyword), so its audio can be chosen (T-039). */
  anime: boolean;
}

/** TMDB's "anime" keyword, the one Seerr goes by. */
const ANIME_KEYWORD = 210024;

interface SeerrSeason { seasonNumber?: unknown; name?: unknown; episodeCount?: unknown; status?: unknown }
interface SeerrRequest { status?: unknown; seasons?: SeerrSeason[] }
interface SeerrMediaInfo { status?: unknown; seasons?: SeerrSeason[]; requests?: SeerrRequest[] }

const int = (v: unknown): number | null => (typeof v === "number" && Number.isInteger(v) ? v : null);

/** Seasons of a show from Seerr's TV details, each with its state. Pure. */
export function seasonChoices(seasons: SeerrSeason[] | undefined, info: SeerrMediaInfo | undefined): SeasonChoice[] {
  const byNumber = new Map<number, number>();
  for (const s of info?.seasons ?? []) {
    const n = int(s.seasonNumber), st = int(s.status);
    if (n !== null && st !== null) byNumber.set(n, st);
  }
  // A request still waiting (or approved, before Seerr marks the season).
  // Declined, failed and completed ones don't hold a season back.
  for (const r of info?.requests ?? []) {
    if (r.status !== REQUEST.PENDING && r.status !== REQUEST.APPROVED) continue;
    for (const s of r.seasons ?? []) {
      const n = int(s.seasonNumber);
      if (n === null || (byNumber.get(n) ?? 1) > SEERR.PENDING) continue;
      byNumber.set(n, r.status === REQUEST.PENDING ? SEERR.PENDING : SEERR.PROCESSING);
    }
  }
  return (seasons ?? [])
    .map((s) => ({ n: int(s.seasonNumber), s }))
    .filter((x): x is { n: number; s: SeerrSeason } => x.n !== null && x.n > 0)
    .sort((a, b) => a.n - b.n)
    .map(({ n, s }) => ({
      number: n,
      name: typeof s.name === "string" && s.name.trim() ? s.name.trim() : `Season ${n}`,
      episodes: int(s.episodeCount),
      status: statusFrom(byNumber.get(n), null),
    }));
}

/**
 * What's become of a title, for its details page: Seerr's status (with the
 * queue's percentage while it downloads) and, for a show, its seasons.
 */
export async function requestInfo(env: MediaEnv, type: MediaType, tmdbId: number): Promise<RequestInfo> {
  const [answer, percents] = await Promise.all([
    seerr(env, "GET", `/${type}/${tmdbId}`),
    queuePercents(env, KIND_OF[type]).catch(() => new Map<number, number>()),
  ]);
  if (answer.status === 404) return { status: null, seasons: [], anime: false };
  if (answer.status === 403) throw new MediaError("no_key", "Seerr");
  if (answer.status !== 200) throw new MediaError("bad_response", "Seerr");
  const data = answer.data as { mediaInfo?: SeerrMediaInfo; seasons?: SeerrSeason[]; keywords?: { id?: unknown }[] } | null;
  const info = data?.mediaInfo;
  return {
    status: statusFrom(int(info?.status), percents.get(tmdbId)),
    seasons: type === "tv" ? seasonChoices(data?.seasons, info) : [],
    anime: type === "tv" && Array.isArray(data?.keywords) && data.keywords.some((k) => k?.id === ANIME_KEYWORD),
  };
}

// ---------- the person's own requests (Home, T-035) ----------

export const MY_REQUESTS = 6;

export interface MyRequest {
  /** "request:<id>". */
  key: string;
  type: MediaType;
  tmdbId: number;
  title: string;
  /** "Seasons 1–3", "Season 2", "All seasons"; null for a movie. */
  seasons: string | null;
  status: MediaStatus;
  /** ISO time it was asked for. */
  date: string | null;
}

interface SeerrListedRequest {
  id?: unknown;
  status?: unknown;
  createdAt?: unknown;
  type?: unknown;
  media?: { tmdbId?: unknown; mediaType?: unknown; status?: unknown };
  seasons?: { seasonNumber?: unknown }[];
}

/** "Season 2", "Seasons 1–3", "Seasons 1, 3"; null when there are none. Pure. */
export function seasonsLabel(numbers: number[]): string | null {
  const ns = [...new Set(numbers.filter((n) => Number.isInteger(n) && n > 0))].sort((a, b) => a - b);
  if (!ns.length) return null;
  if (ns.length === 1) return `Season ${ns[0]}`;
  const run = ns.every((n, i) => i === 0 || n === ns[i - 1] + 1);
  return `Seasons ${run ? `${ns[0]}–${ns[ns.length - 1]}` : ns.join(", ")}`;
}

/**
 * What a request of the person's has come to: Seerr's request status first
 * (waiting, declined), then the title's own (downloading with the queue's
 * percentage, available). Pure.
 */
export function myRequestStatus(requestStatus: number | null, mediaStatus: number | null, percent: number | null | undefined): MediaStatus {
  if (requestStatus === REQUEST.PENDING) return { kind: "waiting", label: "Waiting for approval" };
  if (requestStatus === REQUEST.DECLINED) return { kind: "declined", label: "Not approved" };
  // Seerr couldn't hand it to Sonarr or Radarr: an admin can retry it in Seerr.
  if (requestStatus === REQUEST.FAILED) return { kind: "failed", label: "Didn't go through" };
  const status = statusFrom(mediaStatus, percent);
  if (status) return status;
  return requestStatus === REQUEST.COMPLETED ? { kind: "available", label: "Available" } : { kind: "requested", label: "Requested" };
}

/**
 * The signed-in person's latest requests (newest first), as Seerr has them.
 * Someone Seerr doesn't know yet has none: Home never makes a Seerr user.
 */
export async function myRequests(env: MediaEnv, user: User): Promise<MyRequest[]> {
  const as = await findSeerrUser(env, user);
  if (as === null) return [];
  const [answer, tv, movies] = await Promise.all([
    seerr(env, "GET", `/request?take=${MY_REQUESTS}&skip=0&filter=all&sort=added&sortDirection=desc&requestedBy=${as}`),
    queuePercents(env, "series").catch(() => new Map<number, number>()),
    queuePercents(env, "movies").catch(() => new Map<number, number>()),
  ]);
  if (answer.status === 403) throw new MediaError("no_key", "Seerr");
  if (answer.status !== 200) throw new MediaError("bad_response", "Seerr");
  const results = (answer.data as { results?: unknown })?.results;
  const listed = (Array.isArray(results) ? results : []) as SeerrListedRequest[];
  // Seerr's list has no titles: ask for each title once (Seerr caches TMDB).
  const out = await Promise.all(listed.slice(0, MY_REQUESTS).map(async (r): Promise<MyRequest | null> => {
    const id = int(r.id), tmdbId = int(r.media?.tmdbId);
    const type = r.media?.mediaType === "tv" || r.media?.mediaType === "movie" ? r.media.mediaType : r.type === "tv" || r.type === "movie" ? r.type : null;
    // Seerr's own: only this person's requests come back; still check, never show another's.
    const by = (r as { requestedBy?: { id?: unknown } }).requestedBy?.id;
    if (id === null || tmdbId === null || type === null || (by !== undefined && by !== as)) return null;
    let title: string | null = null;
    try {
      const d = await seerr(env, "GET", `/${type}/${tmdbId}`);
      const data = d.status === 200 ? (d.data as { title?: unknown; name?: unknown } | null) : null;
      const t = type === "movie" ? data?.title : data?.name;
      title = typeof t === "string" && t.trim() ? t.trim() : null;
    } catch (err) {
      if (!(err instanceof MediaError)) throw err;
    }
    const seasons = type === "tv"
      ? seasonsLabel((r.seasons ?? []).map((s) => int(s.seasonNumber)).filter((n): n is number => n !== null))
      : null;
    return {
      key: `request:${id}`,
      type,
      tmdbId,
      title: title ?? (type === "movie" ? "A movie" : "A show"),
      seasons,
      status: myRequestStatus(int(r.status), int(r.media?.status), (type === "tv" ? tv : movies).get(tmdbId)),
      date: typeof r.createdAt === "string" ? r.createdAt : null,
    };
  }));
  return out.filter((r): r is MyRequest => r !== null);
}

export const MEDIA_PAGE = 500;
const MEDIA_PAGES = 40;   // 20,000 titles at most

/** Every title Seerr knows, page by page. */
async function seerrMedia(env: MediaEnv): Promise<unknown[]> {
  const all: unknown[] = [];
  for (let page = 0; page < MEDIA_PAGES; page++) {
    const answer = await seerr(env, "GET", `/media?take=${MEDIA_PAGE}&skip=${page * MEDIA_PAGE}&filter=all&sort=added`);
    if (answer.status === 403) throw new MediaError("no_key", "Seerr");
    if (answer.status !== 200) throw new MediaError("bad_response", "Seerr");
    const results = (answer.data as { results?: unknown })?.results;
    const list = Array.isArray(results) ? results : [];
    all.push(...list);
    if (list.length < MEDIA_PAGE) break;
  }
  return all;
}

/** Everything Seerr knows about, by "tv:<tmdbId>" / "movie:<tmdbId>", for search cards. */
export async function statusIndex(env: MediaEnv): Promise<Map<string, MediaStatus>> {
  const [all, tv, movies] = await Promise.all([
    seerrMedia(env),
    queuePercents(env, "series").catch(() => new Map<number, number>()),
    queuePercents(env, "movies").catch(() => new Map<number, number>()),
  ]);
  const out = new Map<string, MediaStatus>();
  for (const m of all) {
    const item = m as { tmdbId?: unknown; mediaType?: unknown; status?: unknown };
    const id = int(item.tmdbId);
    if (id === null || (item.mediaType !== "tv" && item.mediaType !== "movie")) continue;
    const status = statusFrom(int(item.status), (item.mediaType === "tv" ? tv : movies).get(id));
    if (status) out.set(`${item.mediaType}:${id}`, status);
  }
  return out;
}

// ---------- Sonarr / Radarr queue and history ----------

export interface Download {
  key: string;
  type: MediaType;
  tmdbId: number | null;
  title: string;
  /** "S01E02 · Episode title" for a show. */
  detail: string | null;
  percent: number;
  /** "12 min left", or null. */
  left: string | null;
  state: "downloading" | "queued" | "paused" | "importing" | "attention";
  /** All of it is here, whatever became of it after that. */
  finished: boolean;
  label: string;
  /** What the app says is wrong, when it needs a look (T-040). */
  why: string | null;
  /** The same in plain words, for the usual reasons (T-059). */
  reason: string | null;
}

export interface Arrival {
  key: string;
  type: MediaType;
  tmdbId: number | null;
  title: string;
  detail: string | null;
  /** ISO date. */
  date: string | null;
}

interface ArrRecord {
  id?: unknown;
  title?: unknown;
  sourceTitle?: unknown;
  size?: unknown;
  sizeleft?: unknown;
  timeleft?: unknown;
  status?: unknown;
  trackedDownloadState?: unknown;
  trackedDownloadStatus?: unknown;
  statusMessages?: unknown;
  errorMessage?: unknown;
  date?: unknown;
  series?: { title?: unknown; tmdbId?: unknown; tvdbId?: unknown };
  episode?: { seasonNumber?: unknown; episodeNumber?: unknown; title?: unknown };
  movie?: { title?: unknown; tmdbId?: unknown };
}

export const arrGet = (env: MediaEnv, kind: ArrKind, path: string) => arrCall(env, kind, "GET", path);
export const arrSend = (env: MediaEnv, kind: ArrKind, method: "PUT" | "POST", path: string, body: unknown) => arrCall(env, kind, method, path, body);

async function arrCall(env: MediaEnv, kind: ArrKind, method: "GET" | "PUT" | "POST", path: string, body?: unknown): Promise<unknown> {
  const [service, conf] = kind === "series" ? (["Sonarr", env.sonarr] as const) : (["Radarr", env.radarr] as const);
  if (!conf.key) throw new MediaError("no_key", service);
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), env.timeoutMs ?? MEDIA_TIMEOUT_MS);
  try {
    let res: Response;
    try {
      res = await env.fetchImpl(`${conf.base}${path}`, {
        method, body: body === undefined ? undefined : JSON.stringify(body),
        headers: { accept: "application/json", "x-api-key": conf.key, ...(body === undefined ? {} : { "content-type": "application/json" }) }, cache: "no-store", redirect: "manual", signal: controller.signal });
    } catch {
      throw new MediaError("unreachable", service);
    }
    if (res.status === 401 || res.status === 403) throw new MediaError("no_key", service);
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

const records = (data: unknown): ArrRecord[] => {
  const list = (data as { records?: unknown })?.records;
  return Array.isArray(list) ? (list as ArrRecord[]) : [];
};
const text = (v: unknown) => (typeof v === "string" && v.trim() ? v.trim() : null);
const pad = (n: unknown) => (typeof n === "number" ? String(n).padStart(2, "0") : "??");

function episodeLine(r: ArrRecord): string | null {
  if (!r.episode) return null;
  const code = `S${pad(r.episode.seasonNumber)}E${pad(r.episode.episodeNumber)}`;
  const name = text(r.episode.title);
  return name ? `${code} · ${name}` : code;
}

/** "01:02:03" or "1.02:03:04" (days) → "1 h 2 min left". */
export function timeLeft(v: unknown): string | null {
  if (typeof v !== "string") return null;
  const m = /^(?:(\d+)\.)?(\d{1,2}):(\d{2}):(\d{2})$/.exec(v.trim());
  if (!m) return null;
  const total = Number(m[1] ?? 0) * 1440 + Number(m[2]) * 60 + Number(m[3]) + (Number(m[4]) > 0 ? 1 : 0);
  if (total <= 1) return "under a minute left";
  const days = Math.floor(total / 1440), hours = Math.floor((total % 1440) / 60), mins = total % 60;
  if (days) return `${days} d ${hours} h left`;
  return hours ? `${hours} h ${mins} min left` : `${mins} min left`;
}

/** The app's own words for what's wrong with a queue entry, the first few. */
function trouble(r: ArrRecord): string {
  return troubles(r).slice(0, 3).join(" ").slice(0, 400) || "The app doesn't say why.";
}

/** The usual reasons, as Sonarr 4 and Radarr word them (T-059). */
const PLAIN: [RegExp, string][] = [
  [/^Not an? .*upgrade for existing/i, "Already in the library in the same or better quality, so this copy wasn't used."],
  [/stalled with no connections/i, "Nobody is sharing it right now. It carries on by itself if someone does."],
];

/** Plain words when every reason given is a usual one; null otherwise. */
function plainReason(r: ArrRecord): string | null {
  const said = troubles(r).map((m) => PLAIN.find(([words]) => words.test(m))?.[1] ?? null);
  return said.length && !said.includes(null) ? [...new Set(said)].join(" ") : null;
}

function troubles(r: ArrRecord): string[] {
  const listed = (Array.isArray(r.statusMessages) ? r.statusMessages : []) as ({ title?: unknown; messages?: unknown } | null)[];
  const said = listed.flatMap((m) => {
    // Some reasons have only a title ("One or more episodes expected in this release were not imported…").
    const messages = Array.isArray(m?.messages) ? m.messages : [];
    return messages.length ? messages : [m?.title];
  }).map(text);
  return [...new Set([text(r.errorMessage), ...said])].filter((m): m is string => m !== null);
}

/** One queue entry as the Downloads view shows it. Pure. */
export function downloadFrom(r: ArrRecord, kind: ArrKind): Download | null {
  const type: MediaType = kind === "series" ? "tv" : "movie";
  const owner = kind === "series" ? r.series : r.movie;
  const title = text(owner?.title) ?? text(r.title);
  if (!title) return null;
  const size = typeof r.size === "number" ? r.size : 0;
  const left = typeof r.sizeleft === "number" ? r.sizeleft : size;
  const tracked = text(r.trackedDownloadState), health = text(r.trackedDownloadStatus), status = text(r.status);
  const finished = status === "completed" || (tracked?.startsWith("import") ?? false) || (size > 0 && left <= 0);
  // 100 only when it's all here: the last few MB can be what's missing.
  const percent = finished ? 100 : size > 0 ? Math.max(0, Math.min(99, Math.round(((size - left) / size) * 100))) : 0;
  let state: Download["state"] = "downloading";
  // A warning about one that is still coming in can wait until it's here.
  const moving = status === "downloading" && !finished;
  if ((health === "warning" && !moving) || health === "error" || status === "failed" || status === "warning") state = "attention";
  else if (tracked === "importPending" || tracked === "importing" || status === "completed") state = "importing";
  else if (status === "queued" || status === "delay") state = "queued";
  else if (status === "paused") state = "paused";
  const labels = { downloading: "Downloading", queued: "Queued", paused: "Paused", importing: "Moving into the library", attention: "Needs a look" };
  return {
    key: `${type}:q:${typeof r.id === "number" ? r.id : title}`,
    type,
    tmdbId: int(owner?.tmdbId) || null,   // Sonarr's 0: it has none
    title,
    detail: kind === "series" ? episodeLine(r) : null,
    percent,
    left: state === "downloading" ? timeLeft(r.timeleft) : null,
    state,
    label: labels[state],
    finished,
    why: state === "attention" ? trouble(r) : null,
    reason: state === "attention" ? plainReason(r) : null,
  };
}

const QUEUE_PATH: Record<ArrKind, string> = {
  series: "/api/v3/queue?page=1&pageSize=100&includeSeries=true&includeEpisode=true",
  movies: "/api/v3/queue?page=1&pageSize=100&includeMovie=true",
};
// eventType 3: imported into the library (DownloadFolderImported, in both apps).
const HISTORY_PATH: Record<ArrKind, string> = {
  series: "/api/v3/history?page=1&pageSize=12&sortKey=date&sortDirection=descending&eventType=3&includeSeries=true&includeEpisode=true",
  movies: "/api/v3/history?page=1&pageSize=12&sortKey=date&sortDirection=descending&eventType=3&includeMovie=true",
};

/** Queue or history entries, their shows with the TMDB ids Sonarr lacks (T-058). */
async function entries(env: MediaEnv, kind: ArrKind, path: string): Promise<ArrRecord[]> {
  const list = records(await arrGet(env, kind, path));
  if (kind !== "series") return list;
  const shows = await fillTmdbIds(env, list.map((r) => r.series ?? {}));
  return list.map((r, i) => (r.series ? { ...r, series: shows[i] } : r));
}

export async function queue(env: MediaEnv, kind: ArrKind): Promise<Download[]> {
  return (await entries(env, kind, QUEUE_PATH[kind])).map((r) => downloadFrom(r, kind)).filter((d): d is Download => d !== null);
}

/** Per TMDB id, how far along its downloads are (a show: the average of its episodes). Stuck ones don't count (T-059). */
export async function queuePercents(env: MediaEnv, kind: ArrKind): Promise<Map<number, number>> {
  const sums = new Map<number, { total: number; n: number }>();
  for (const d of await queue(env, kind)) {
    if (d.tmdbId === null || d.state === "attention") continue;
    const s = sums.get(d.tmdbId) ?? { total: 0, n: 0 };
    s.total += d.percent;
    s.n += 1;
    sums.set(d.tmdbId, s);
  }
  return new Map([...sums].map(([id, s]) => [id, s.total / s.n]));
}

export function arrivalFrom(r: ArrRecord, kind: ArrKind): Arrival | null {
  const type: MediaType = kind === "series" ? "tv" : "movie";
  const owner = kind === "series" ? r.series : r.movie;
  const title = text(owner?.title) ?? text(r.sourceTitle);
  if (!title) return null;
  const date = text(r.date);
  return {
    key: `${type}:h:${typeof r.id === "number" ? r.id : `${title}:${date}`}`,
    type,
    tmdbId: int(owner?.tmdbId) || null,   // Sonarr's 0: it has none
    title,
    detail: kind === "series" ? episodeLine(r) : null,
    date: date && !Number.isNaN(Date.parse(date)) ? date : null,
  };
}

export async function arrivals(env: MediaEnv, kind: ArrKind): Promise<Arrival[]> {
  return (await entries(env, kind, HISTORY_PATH[kind])).map((r) => arrivalFrom(r, kind)).filter((a): a is Arrival => a !== null);
}

export interface Activity {
  /** On their way: downloading, queued, paused or moving into the library. */
  downloading: Download[];
  /** Stuck, or finished but not taken in: they need a look (T-059). */
  stuck: Download[];
  arrived: Arrival[];
  /** Plain words per app that couldn't be asked. */
  problems: string[];
}

/** What's downloading now and what came in lately, across the media kinds that are on. */
export async function activity(env: MediaEnv, kinds: ArrKind[], explain: (err: unknown) => string): Promise<Activity> {
  const out: Activity = { downloading: [], stuck: [], arrived: [], problems: [] };
  await Promise.all(kinds.map(async (kind) => {
    try {
      const [q, h] = await Promise.all([queue(env, kind), arrivals(env, kind)]);
      out.downloading.push(...q.filter((d) => d.state !== "attention"));
      out.stuck.push(...q.filter((d) => d.state === "attention"));
      out.arrived.push(...h);
    } catch (err) {
      out.problems.push(explain(err));
    }
  }));
  out.downloading.sort((a, b) => b.percent - a.percent || a.title.localeCompare(b.title));
  out.stuck.sort((a, b) => a.title.localeCompare(b.title) || (a.detail ?? "").localeCompare(b.detail ?? "", undefined, { numeric: true }));
  out.arrived.sort((a, b) => (b.date ?? "").localeCompare(a.date ?? ""));
  out.arrived = out.arrived.slice(0, 12);
  return out;
}
