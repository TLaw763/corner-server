/** GET /api/library/<series|movies>: the person's Jellyfin library of that kind (T-024, Clarence's path, D-010). */
import { hubState } from "../../../../core/hub";
import { explain, kindsOn, library, mediaEnv, MediaError, type MediaKind } from "../../../../core/media";
import { unauthorized, userFromRequest } from "../../../../core/session";

export const dynamic = "force-dynamic";

const NO_STORE = { "cache-control": "no-store" };

export async function GET(request: Request, { params }: { params: Promise<{ kind: string }> }) {
  const user = userFromRequest(request);
  if (!user) return unauthorized();
  const { kind } = await params;
  const state = hubState();
  const on = state.ok ? kindsOn(state.config.modules.map((m) => m.id)) : [];
  if (!on.includes(kind as MediaKind)) {
    return Response.json({ error: "not_found", message: `no '${kind}' library on this server` }, { status: 404, headers: NO_STORE });
  }
  try {
    const items = await library(mediaEnv(), user.id, kind as MediaKind);
    return Response.json({ kind, items }, { headers: NO_STORE });
  } catch (err) {
    const status = err instanceof MediaError && err.code === "no_key" ? 503 : 502;
    return Response.json({ error: "library_unavailable", message: explain(err) }, { status, headers: NO_STORE });
  }
}
