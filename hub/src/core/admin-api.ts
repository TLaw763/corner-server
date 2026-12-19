/**
 * Shared checks for the admin API (/api/admin/*, T-023 step 3): signed in as
 * a Jellyfin admin, and for changes, from the hub's own pages and as JSON.
 */
import type { User } from "./auth";
import { isForeign } from "./same-origin";
import { unauthorized, userFromRequest } from "./session";

export const NO_STORE = { "cache-control": "no-store" };
/** A theme is about 1 KB; anything far bigger isn't one. */
export const MAX_BODY = 32 * 1024;

export function answer(status: number, body: object, headers: Record<string, string> = {}): Response {
  return Response.json(body, { status, headers: { ...NO_STORE, ...headers } });
}

/** The signed-in admin, or the response to send instead. */
export function requireAdmin(request: Request): User | Response {
  const user = userFromRequest(request);
  if (!user) return unauthorized();
  if (!user.isAdmin) return answer(403, { error: "Only Jellyfin admins can do this." });
  return user;
}

/** For a change: the admin and the request's JSON body, or the response to send instead. */
export async function requireAdminChange(request: Request): Promise<{ user: User; body: unknown } | Response> {
  if (isForeign(request)) return answer(403, { error: "Change this from the hub itself." });
  const user = requireAdmin(request);
  if (user instanceof Response) return user;
  // JSON only: a form on another site can't send it without the browser asking first.
  if (!(request.headers.get("content-type") ?? "").toLowerCase().startsWith("application/json")) {
    return answer(415, { error: "Send it as JSON." });
  }
  const text = await request.text();
  if (text.length > MAX_BODY) return answer(413, { error: "That's too big for a theme." });
  try {
    return { user, body: JSON.parse(text) };
  } catch {
    return answer(400, { error: "That isn't valid JSON." });
  }
}

/** For a delete: the admin, from the hub's own pages. */
export function requireAdminDelete(request: Request): User | Response {
  if (isForeign(request)) return answer(403, { error: "Change this from the hub itself." });
  return requireAdmin(request);
}
