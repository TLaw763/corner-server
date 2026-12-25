/**
 * /api/admin/sign-in (T-046): whether the download apps ask for a login.
 * GET lists them; PUT changes one: {"app", "on": true, "username", "password"}
 * (qBittorrent: no login, it keeps corner's) or {"app", "on": false}.
 */
import { answer, requireAdmin, requireAdminChange } from "../../../../core/admin-api";
import { hubState } from "../../../../core/hub";
import { isSignInApp, loginProblem, readSignIn, signInApps, signInEnv, SignInError, turnOff, turnOn } from "../../../../core/sign-in";

export const dynamic = "force-dynamic";

function appsHere() {
  const state = hubState();
  return state.ok ? signInApps(state.config.modules.map((m) => m.id)) : [];
}

export async function GET(request: Request): Promise<Response> {
  const user = requireAdmin(request);
  if (user instanceof Response) return user;
  return answer(200, { apps: await readSignIn(signInEnv(), appsHere()) });
}

export async function PUT(request: Request): Promise<Response> {
  const checked = await requireAdminChange(request);
  if (checked instanceof Response) return checked;
  const body = (checked.body ?? {}) as { app?: unknown; on?: unknown; username?: unknown; password?: unknown };
  if (!isSignInApp(body.app) || !appsHere().includes(body.app)) return answer(404, { error: "That app isn't on this server." });
  if (typeof body.on !== "boolean") return answer(400, { error: "Say on or off." });
  if (body.on && body.app !== "qbittorrent") {
    const problem = loginProblem(body.username, body.password);
    if (problem) return answer(400, { error: problem });
  }
  try {
    const login = { username: String(body.username ?? ""), password: String(body.password ?? "") };
    return answer(200, { app: body.on ? await turnOn(signInEnv(), body.app, login) : await turnOff(signInEnv(), body.app) });
  } catch (err) {
    if (err instanceof SignInError) return answer(502, { error: err.message });
    throw err;
  }
}
