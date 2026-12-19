import { clearedCookie, deleteSession, tokenFromCookies } from "../../../../core/auth";
import { getDb } from "../../../../core/db";
import { getKey } from "../../../../core/session";

export const dynamic = "force-dynamic";

/**
 * Sign out (T-022): ends the session on the server too. A plain form POST
 * (works without JavaScript) gets a redirect to the sign-in page; a fetch
 * asking for JSON gets JSON, as on Clarence.
 */
export function POST(request: Request): Response {
  // Only from the hub's own pages: another site's form mustn't sign people out.
  const site = request.headers.get("sec-fetch-site");
  const origin = request.headers.get("origin");
  const host = request.headers.get("host");
  let foreign = site !== null && site !== "same-origin" && site !== "none";
  if (origin && origin !== "null") {
    try {
      foreign ||= new URL(origin).host !== host;
    } catch {
      foreign = true;
    }
  }
  if (foreign) return Response.json({ error: "Sign out from the hub itself." }, { status: 403, headers: { "cache-control": "no-store" } });
  deleteSession(getDb(), getKey(), tokenFromCookies(request.headers.get("cookie")));
  const headers = { "set-cookie": clearedCookie(), "cache-control": "no-store" };
  if ((request.headers.get("accept") ?? "").includes("application/json")) {
    return Response.json({ ok: true }, { headers });
  }
  return new Response(null, { status: 303, headers: { ...headers, location: "/login" } });
}
