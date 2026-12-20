/**
 * GET /api/activity (T-025, Clarence's path): what Sonarr and Radarr are
 * downloading now and what came in lately. Read-only; pausing and deleting
 * stay in qBittorrent's own page.
 */
import { hubState } from "../../../core/hub";
import { explain, kindsOn, mediaEnv } from "../../../core/media";
import { activity } from "../../../core/requests";
import { unauthorized, userFromRequest } from "../../../core/session";

export const dynamic = "force-dynamic";

export async function GET(request: Request): Promise<Response> {
  if (!userFromRequest(request)) return unauthorized();
  const state = hubState();
  const on = state.ok ? state.config.modules.map((m) => m.id) : [];
  if (!on.includes("downloads")) {
    return Response.json({ error: "not_found", message: "Downloads come with the downloads module." }, { status: 404, headers: { "cache-control": "no-store" } });
  }
  return Response.json(await activity(mediaEnv(), kindsOn(on), explain), { headers: { "cache-control": "no-store" } });
}
