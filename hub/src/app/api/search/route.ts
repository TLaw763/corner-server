/**
 * GET /api/search?q=…[&kind=series|movies|anime] (T-024, Clarence's path, D-010):
 * Sonarr's and Radarr's lookups for the libraries turned on, each result
 * marked when it's already in the person's Jellyfin library. No adding yet (D-025).
 */
import { hubState } from "../../../core/hub";
import { explain, librariesOn, mediaEnv, search, type MediaCard, type MediaKind } from "../../../core/media";
import { unauthorized, userFromRequest } from "../../../core/session";

export const dynamic = "force-dynamic";

export async function GET(request: Request) {
  const user = userFromRequest(request);
  if (!user) return unauthorized();
  const url = new URL(request.url);
  const q = (url.searchParams.get("q") ?? "").trim();
  const only = url.searchParams.get("kind");
  const state = hubState();
  let kinds = state.ok ? librariesOn(state.config.modules.map((m) => m.id)) : [];
  if (only) kinds = kinds.filter((k) => k === only);
  const env = mediaEnv();
  const results: Partial<Record<MediaKind, MediaCard[]>> = {};
  const errors: Partial<Record<MediaKind, string>> = {};
  await Promise.all(kinds.map(async (kind) => {
    try {
      results[kind] = q ? await search(env, user.id, kind, q) : [];
    } catch (err) {
      results[kind] = [];
      errors[kind] = explain(err);
    }
  }));
  return Response.json({ q, ...results, ...(Object.keys(errors).length ? { errors } : {}) }, { headers: { "cache-control": "no-store" } });
}
