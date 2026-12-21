/**
 * POST /api/audio (T-039): put an anime already in Sonarr on another audio.
 * Jellyfin admins only, from the hub's own pages: with `search` it replaces
 * episodes. A plain form (303 back to the show's page, ?req=<outcome code>)
 * with `id` (TMDB), `audio` and an optional `search`.
 */
import { audioSettings, changeAudio, isAudio } from "../../../core/audio";
import { hubState } from "../../../core/hub";
import { mediaEnv, MediaError } from "../../../core/media";
import { isForeign } from "../../../core/same-origin";
import { unauthorized, userFromRequest } from "../../../core/session";

export const dynamic = "force-dynamic";

const refuse = (status: number, error: string, message: string) =>
  Response.json({ error, message }, { status, headers: { "cache-control": "no-store" } });

export async function POST(request: Request): Promise<Response> {
  if (isForeign(request)) return refuse(403, "forbidden", "Not from the hub's own pages.");
  const user = userFromRequest(request);
  if (!user) return unauthorized();
  if (!user.isAdmin) return refuse(403, "forbidden", "Only an admin can change a show's audio.");
  const state = hubState();
  const settings = state.ok ? audioSettings(state.config) : null;
  if (!settings) return refuse(404, "not_found", "Audio choices come with the anime module.");
  let form: FormData;
  try {
    form = await request.formData();
  } catch {
    return refuse(400, "bad_request", "A form with a TMDB id and an audio choice.");
  }
  const id = String(form.get("id") ?? ""), audio = form.get("audio");
  if (!/^[1-9]\d{0,8}$/.test(id) || !isAudio(audio)) return refuse(400, "bad_request", "A form with a TMDB id and an audio choice.");
  let outcome: string;
  try {
    const search = form.get("search") !== null;
    outcome = !(await changeAudio(mediaEnv(), Number(id), audio, search, settings)) ? "audio-missing" : search ? "audio-searching" : "audio-changed";
  } catch (err) {
    if (!(err instanceof MediaError)) throw err;
    outcome = "audio-failed";
  }
  return new Response(null, { status: 303, headers: { location: `/details/tv/${id}?req=${outcome}`, "cache-control": "no-store" } });
}
