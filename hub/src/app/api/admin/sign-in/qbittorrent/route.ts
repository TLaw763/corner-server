import { answer, requireAdminChange } from "../../../../../core/admin-api";
import { hubState } from "../../../../../core/hub";
import { QBIT_USER, signInApps } from "../../../../../core/sign-in";

export const dynamic = "force-dynamic";

/**
 * qBittorrent's login, for an admin who asks to see it (T-046): corner made
 * it, so nobody has typed it. A POST from the hub's own page, so no link or
 * other site can fetch it, and it's never part of a page.
 */
export async function POST(request: Request): Promise<Response> {
  const checked = await requireAdminChange(request);
  if (checked instanceof Response) return checked;
  const state = hubState();
  const password = process.env.QBIT_PASSWORD;
  if (!password || !state.ok || !signInApps(state.config.modules.map((m) => m.id)).includes("qbittorrent")) {
    return answer(404, { error: "qBittorrent isn't on this server." });
  }
  return answer(200, { username: QBIT_USER, password });
}
