import { createSession, sessionCookie } from "../../../../core/auth";
import { getDb } from "../../../../core/db";
import { authenticate } from "../../../../core/jellyfin";
import { getKey, getLimit } from "../../../../core/session";

export const dynamic = "force-dynamic";

const NO_STORE = { "cache-control": "no-store" };

function answer(status: number, body: object, headers: Record<string, string> = {}): Response {
  return Response.json(body, { status, headers: { ...NO_STORE, ...headers } });
}

/** Sign in with a Jellyfin account (T-022). Same path as Clarence's hub (D-010). */
export async function POST(request: Request): Promise<Response> {
  // JSON only: a form on another site can't send it without the browser asking first.
  if (!(request.headers.get("content-type") ?? "").toLowerCase().startsWith("application/json")) {
    return answer(415, { error: "Send the sign-in as JSON." });
  }
  let body: { username?: unknown; password?: unknown };
  try {
    body = await request.json();
  } catch {
    return answer(400, { error: "Invalid request body." });
  }
  const username = typeof body.username === "string" ? body.username.trim() : "";
  const password = typeof body.password === "string" ? body.password : "";
  if (!username) return answer(400, { error: "Please enter your Jellyfin username." });
  if (username.length > 128 || password.length > 1024) return answer(400, { error: "That username or password is too long." });

  const limit = getLimit();
  const wait = limit.blocked(username);
  if (wait > 0) {
    const seconds = Math.ceil(wait / 1000);
    return answer(429, { error: `Too many tries for this username. Wait ${seconds} seconds, then try again.` }, { "retry-after": String(seconds) });
  }
  // Counted before Jellyfin answers (no await since blocked()), so a burst of requests can't get past.
  const at = Date.now();
  limit.attempt(username, at);

  const result = await authenticate(username, password);
  if (!result.ok) {
    if (result.reason === "wrong") {
      return answer(401, {
        error: "Wrong username or password. After a few wrong tries Jellyfin locks the account; a Jellyfin admin can unlock it (Dashboard → Users).",
      });
    }
    limit.forgive(username, at);
    return answer(502, { error: "Could not reach Jellyfin right now. Try again in a moment." });
  }
  limit.succeed(username);

  let session: { token: string; expiresAt: number };
  try {
    session = createSession(getDb(), getKey(), result.user);
  } catch (err) {
    console.error(`sign-in for ${result.user.name}: can't save the session: ${(err as Error).message}`);
    return answer(500, { error: "The hub can't save sign-ins right now (its state folder). Run corner doctor on the server." });
  }
  return answer(200, { ok: true, name: result.user.name, isAdmin: result.user.isAdmin }, { "set-cookie": sessionCookie(session.token, session.expiresAt) });
}

export function GET(): Response {
  return answer(405, { error: "Use POST." }, { allow: "POST" });
}
