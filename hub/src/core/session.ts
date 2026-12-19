/** Sessions for the running server: the shared database, key and failure limit (T-022). */
import { cookies } from "next/headers";
import { SESSION_COOKIE, readSession, sessionKey, tokenFromCookies, type User } from "./auth";
import { getDb, stateDir } from "./db";
import { FailureLimit } from "./limit";

// On globalThis: Next may load this file once per route bundle, and the
// failure limit must be one per server.
const shared = globalThis as typeof globalThis & { __cornerKey?: Buffer; __cornerLimit?: FailureLimit };

export function getKey(): Buffer {
  if (!shared.__cornerKey) shared.__cornerKey = sessionKey(stateDir());
  return shared.__cornerKey;
}

export function getLimit(): FailureLimit {
  if (!shared.__cornerLimit) shared.__cornerLimit = new FailureLimit();
  return shared.__cornerLimit;
}

/** The signed-in user for a route handler's request, or null. */
export function userFromRequest(request: Request): User | null {
  return readSession(getDb(), getKey(), tokenFromCookies(request.headers.get("cookie")));
}

/** The signed-in user for a page (server component), or null. */
export async function currentUser(): Promise<User | null> {
  const token = (await cookies()).get(SESSION_COOKIE)?.value;
  return readSession(getDb(), getKey(), token);
}

export function unauthorized(): Response {
  return Response.json(
    { error: "unauthorized", message: "Sign in first." },
    { status: 401, headers: { "cache-control": "no-store" } },
  );
}
