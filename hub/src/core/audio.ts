/**
 * Audio of an anime (T-039): original, English dub or both, chosen when it is
 * asked for, and changed later by an admin. Each choice is one of the quality
 * profiles the anime module makes in Sonarr (modules/anime/setup/animekit.py),
 * found by name. Sonarr has one profile per show, so this is per show.
 */
import { arrSend, arrGet, seerr } from "./requests";
import { MediaError, tvdbIdOfShow, type MediaEnv } from "./media";
import type { HubJson } from "./config";

export type Audio = "japanese" | "dub" | "dual" | "any";
export const AUDIO_LABEL: Record<Audio, string> = {
  japanese: "Original (Japanese)",
  dub: "English dub",
  dual: "Both in one file",
  any: "Whatever comes first",
};
const ANIME_PROFILE: Record<Exclude<Audio, "any">, string> = {
  japanese: "Anime - Japanese",
  dub: "Anime - English Dub",
  dual: "Anime - Dual Audio",
};
const QUALITY_PROFILE: Record<string, string> = { "1080p": "HD-1080p", "720p": "HD-720p" };

export const isAudio = (v: unknown): v is Audio => typeof v === "string" && Object.hasOwn(AUDIO_LABEL, v);

export interface AudioSettings {
  /** What Seerr gives a request that says nothing: the anime module's `audio`. */
  usual: Audio;
  /** The series module's profile, which "any" means. */
  anyProfile: string;
}

/** Null when the anime module (or series, which it needs) is off. */
export function audioSettings(config: HubJson): AudioSettings | null {
  const anime = config.modules.find((m) => m.id === "anime");
  const series = config.modules.find((m) => m.id === "series");
  if (!anime || !series) return null;
  return {
    usual: isAudio(anime.settings.audio) ? anime.settings.audio : "any",
    anyProfile: QUALITY_PROFILE[String(series.settings.quality)] ?? QUALITY_PROFILE["1080p"],
  };
}

/** What a request may pick, the usual one first. "Whatever comes first" only where that is the usual. */
export function requestChoices(usual: Audio): Audio[] {
  const rest = (["japanese", "dub", "dual"] as Audio[]).filter((a) => a !== usual);
  return [usual, ...rest];
}

const profileName = (audio: Audio, s: AudioSettings) => (audio === "any" ? s.anyProfile : ANIME_PROFILE[audio]);

interface Profile { id?: unknown; name?: unknown }
interface Series { id?: unknown; tmdbId?: unknown; tvdbId?: unknown; qualityProfileId?: unknown; path?: unknown }

async function profiles(env: MediaEnv): Promise<Map<string, number>> {
  const data = await arrGet(env, "series", "/api/v3/qualityprofile");
  const out = new Map<string, number>();
  for (const p of Array.isArray(data) ? (data as Profile[]) : []) {
    if (typeof p.name === "string" && Number.isInteger(p.id)) out.set(p.name, p.id as number);
  }
  return out;
}

/** Sonarr's id for a choice's profile. Throws bad_response if the profile was renamed or deleted. */
export async function profileFor(env: MediaEnv, audio: Audio, s: AudioSettings): Promise<number> {
  const id = (await profiles(env)).get(profileName(audio, s));
  if (id === undefined) throw new MediaError("bad_response", "Sonarr");
  return id;
}

export interface ShowAudio {
  seriesId: number;
  /** Null: a profile of the owner's own. */
  audio: Audio | null;
  /** In the anime folder, or on one of the anime profiles. */
  anime: boolean;
}

/** The audio a show in Sonarr is on; null when Sonarr doesn't have it. */
export async function showAudio(env: MediaEnv, tmdbId: number, s: AudioSettings): Promise<ShowAudio | null> {
  const [all, byName] = await Promise.all([arrGet(env, "series", "/api/v3/series"), profiles(env)]);
  const list = Array.isArray(all) ? (all as Series[]) : [];
  let show = list.find((x) => x.tmdbId === tmdbId);
  // Sonarr may have it without its TMDB id (T-058).
  const noId = show ? [] : list.filter((x) => !x.tmdbId && x.tvdbId);
  if (noId.length) {
    const tvdbId = await tvdbIdOfShow(env, tmdbId);
    show = noId.find((x) => x.tvdbId === tvdbId);
  }
  if (!show || !Number.isInteger(show.id)) return null;
  const audio = (Object.keys(AUDIO_LABEL) as Audio[]).find((a) => byName.get(profileName(a, s)) === show.qualityProfileId) ?? null;
  const inFolder = typeof show.path === "string" && show.path.startsWith("/data/media/anime/");
  return { seriesId: show.id as number, audio, anime: inFolder || (audio !== null && audio !== "any") };
}

/** Put an anime Sonarr has on another audio; `search`: look now for releases to replace what's there. False: Sonarr doesn't have it as anime. */
export async function changeAudio(env: MediaEnv, tmdbId: number, audio: Audio, search: boolean, s: AudioSettings): Promise<boolean> {
  const show = await showAudio(env, tmdbId, s);
  if (!show?.anime) return false;
  await arrSend(env, "series", "PUT", "/api/v3/series/editor", { seriesIds: [show.seriesId], qualityProfileId: await profileFor(env, audio, s) });
  if (search) await arrSend(env, "series", "POST", "/api/v3/command", { name: "SeriesSearch", seriesId: show.seriesId });
  return true;
}

interface Made { id?: unknown; seasons?: { seasonNumber?: unknown }[]; profileId?: unknown; serverId?: unknown; rootFolder?: unknown; languageProfileId?: unknown; tags?: unknown }

/**
 * Seerr takes a profile only from its admins and drops anyone else's without
 * a word. So for them the hub adds it to their request while it waits for
 * approval, with its own key. True: the request has the profile.
 */
export async function ensureProfile(env: MediaEnv, made: unknown, asked: number[] | "all" | undefined, profileId: number): Promise<boolean> {
  const r = (made ?? {}) as Made;
  if (r.profileId === profileId) return true;
  const seasons = Array.isArray(asked) ? asked
    : (Array.isArray(r.seasons) ? r.seasons : []).map((x) => x?.seasonNumber).filter((n): n is number => Number.isInteger(n));
  if (!Number.isInteger(r.id) || !seasons.length) return false;
  const body: Record<string, unknown> = { mediaType: "tv", seasons, profileId };
  // Seerr clears whatever an edit leaves out: send back what the request had.
  for (const k of ["serverId", "rootFolder", "languageProfileId", "tags"] as const) {
    if (r[k] !== null && r[k] !== undefined) body[k] = r[k];
  }
  const answer = await seerr(env, "PUT", `/request/${r.id}`, body);
  return answer.status === 200 && (answer.data as Made | null)?.profileId === profileId;
}
