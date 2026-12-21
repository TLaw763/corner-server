/**
 * POST /api/request (T-025, Clarence's path, D-010): ask Seerr for a movie
 * or some seasons of a show, as the signed-in person (D-030 decides whether
 * it waits for an admin). From the hub's own pages only.
 *
 * Takes a plain form (the details page and search cards work without
 * JavaScript: answered with a 303 back to `back`, with ?req=<outcome code>;
 * the page turns the code into fixed words, so a link can't put text on
 * it) or JSON `{type, id, seasons?: number[] | "all", audio?}` (answered with JSON,
 * including Seerr's own message when it refuses).
 */
import { audioSettings, ensureProfile, isAudio, profileFor, type Audio } from "../../../core/audio";
import { hubState } from "../../../core/hub";
import { explain, KIND_OF, kindsOn, MediaError, mediaEnv, type MediaType } from "../../../core/media";
import { safeNext } from "../../../core/next-path";
import { requestMedia, RequestRefused } from "../../../core/requests";
import { isForeign } from "../../../core/same-origin";
import { unauthorized, userFromRequest } from "../../../core/session";

export const dynamic = "force-dynamic";

interface Asked { type: MediaType; id: number; seasons?: number[] | "all"; audio?: Audio; back: string; form: boolean }

const noStore = { "cache-control": "no-store" };

async function read(request: Request): Promise<Asked | null> {
  const form = !(request.headers.get("content-type") ?? "").includes("application/json");
  let type: unknown, id: unknown, seasons: unknown, back: unknown, audio: unknown;
  try {
    if (form) {
      const data = await request.formData();
      type = data.get("type");
      id = data.get("id");
      back = data.get("back");
      audio = data.get("audio") ?? undefined;
      seasons = data.get("all") ? "all" : data.getAll("season");
    } else {
      const body = (await request.json()) as Record<string, unknown> | null;
      ({ type, id, seasons, audio } = body ?? {});
    }
  } catch {
    return null;
  }
  if (type !== "tv" && type !== "movie") return null;
  const n = typeof id === "number" ? id : typeof id === "string" && /^\d{1,9}$/.test(id) ? Number(id) : NaN;
  if (!Number.isInteger(n) || n <= 0) return null;
  if (audio !== undefined && (type !== "tv" || !isAudio(audio))) return null;
  let picked: number[] | "all" | undefined;
  if (type === "tv") {
    if (seasons === "all") picked = "all";
    else if (Array.isArray(seasons)) {
      const nums = seasons.map((s) => (typeof s === "number" ? s : typeof s === "string" && /^\d{1,3}$/.test(s) ? Number(s) : NaN));
      if (nums.some((s) => !Number.isInteger(s) || s < 1)) return null;
      picked = [...new Set(nums)].sort((a, b) => a - b);
    }
  }
  const fallback = `/details/${type}/${n}`;
  return { type, id: n, seasons: picked, audio: audio as Audio | undefined, back: typeof back === "string" ? safeNext(back) : fallback, form };
}

function backTo(path: string, outcome: string): Response {
  const url = new URL(path, "http://hub.invalid");
  url.searchParams.set("req", outcome);
  return new Response(null, { status: 303, headers: { location: url.pathname + url.search, ...noStore } });
}

export async function POST(request: Request): Promise<Response> {
  if (isForeign(request)) return Response.json({ error: "forbidden", message: "Not from the hub's own pages." }, { status: 403, headers: noStore });
  const user = userFromRequest(request);
  if (!user) return unauthorized();
  const state = hubState();
  const on = state.ok ? state.config.modules.map((m) => m.id) : [];
  const asked = await read(request);
  if (!asked) return Response.json({ error: "bad_request", message: "A type (tv or movie), a TMDB id, and for a show its seasons." }, { status: 400, headers: noStore });
  if (!on.includes("downloads") || !kindsOn(on).includes(KIND_OF[asked.type])) {
    return Response.json({ error: "not_found", message: "Requests come with the downloads module." }, { status: 404, headers: noStore });
  }
  try {
    const env = mediaEnv();
    // The usual audio is Seerr's own default: nothing to say (T-039).
    const settings = asked.audio && state.ok ? audioSettings(state.config) : null;
    const profileId = settings && asked.audio !== settings.usual ? await profileFor(env, asked.audio!, settings) : undefined;
    const { status, made } = await requestMedia(env, user, asked.type, asked.id, asked.seasons, profileId);
    // The request is made by now: failing to add the audio must not read as "no request".
    const audioKept = profileId === undefined || await ensureProfile(env, made, asked.seasons, profileId).catch(() => false);
    return asked.form
      ? backTo(asked.back, audioKept ? status.kind : "audio-usual")
      : Response.json({ ok: true, status, audioKept }, { headers: noStore });
  } catch (err) {
    if (err instanceof RequestRefused) {
      return asked.form
        ? backTo(asked.back, err.code)
        : Response.json({ error: "refused", message: err.message }, { status: err.httpStatus >= 400 && err.httpStatus < 500 ? 409 : 502, headers: noStore });
    }
    const message = explain(err);
    const notSetUp = err instanceof MediaError && err.code === "no_key";
    return asked.form
      ? backTo(asked.back, notSetUp ? "setup" : "unavailable")
      : Response.json({ error: "unavailable", message }, { status: notSetUp ? 503 : 502, headers: noStore });
  }
}
