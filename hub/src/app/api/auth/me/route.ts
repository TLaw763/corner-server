import { unauthorized, userFromRequest } from "../../../../core/session";

export const dynamic = "force-dynamic";

/** Who is signed in (T-022), as on Clarence's hub. */
export function GET(request: Request): Response {
  const user = userFromRequest(request);
  if (!user) return unauthorized();
  return Response.json({ name: user.name, isAdmin: user.isAdmin }, { headers: { "cache-control": "no-store" } });
}
