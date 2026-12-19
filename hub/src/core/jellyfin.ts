/**
 * Sign-in against Jellyfin (T-022): hub accounts are Jellyfin accounts, and
 * Jellyfin admins are hub admins. The password goes to Jellyfin only; the hub
 * never stores or logs it.
 */
import type { User } from "./auth";

export const JELLYFIN_TIMEOUT_MS = 10_000;

type Fetch = typeof fetch;

export function jellyfinUrl(): string {
  return (process.env.JELLYFIN_URL || "http://jellyfin:8096").replace(/\/+$/, "");
}

function clientHeader(token?: string): string {
  const version = (process.env.CORNER_IMAGE_VERSION || "dev").replace(/"/g, "");
  const base = `MediaBrowser Client="corner hub", Device="corner hub", DeviceId="corner-hub", Version="${version}"`;
  return token ? `${base}, Token="${token}"` : base;
}

export type AuthResult = { ok: true; user: User } | { ok: false; reason: "wrong" | "unreachable" };

async function call(fetchImpl: Fetch, url: string, init: RequestInit, timeoutMs: number): Promise<Response> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetchImpl(url, { ...init, cache: "no-store", redirect: "manual", signal: controller.signal });
  } finally {
    clearTimeout(timer);
  }
}

export async function authenticate(
  username: string,
  password: string,
  { fetchImpl = fetch, base = jellyfinUrl(), timeoutMs = JELLYFIN_TIMEOUT_MS }: { fetchImpl?: Fetch; base?: string; timeoutMs?: number } = {},
): Promise<AuthResult> {
  let res: Response;
  try {
    res = await call(fetchImpl, `${base}/Users/AuthenticateByName`, {
      method: "POST",
      headers: { "content-type": "application/json", accept: "application/json", authorization: clientHeader() },
      body: JSON.stringify({ Username: username, Pw: password }),
    }, timeoutMs);
  } catch {
    return { ok: false, reason: "unreachable" };
  }
  if (res.status === 401 || res.status === 400) return { ok: false, reason: "wrong" };
  if (!res.ok) return { ok: false, reason: "unreachable" };
  let data: { User?: { Id?: unknown; Name?: unknown; Policy?: { IsAdministrator?: unknown } }; AccessToken?: unknown };
  try {
    data = await res.json();
  } catch {
    return { ok: false, reason: "unreachable" };
  }
  const id = data.User?.Id;
  const name = data.User?.Name;
  if (typeof id !== "string" || !id || typeof name !== "string") return { ok: false, reason: "unreachable" };
  // Jellyfin made a session (a "device") for this sign-in; the hub doesn't
  // use it, so end it rather than leave one behind per sign-in.
  if (typeof data.AccessToken === "string" && data.AccessToken) {
    await call(fetchImpl, `${base}/Sessions/Logout`, {
      method: "POST",
      headers: { authorization: clientHeader(data.AccessToken) },
    }, 3000).catch(() => undefined);
  }
  return { ok: true, user: { id, name, isAdmin: data.User?.Policy?.IsAdministrator === true } };
}

/** Whether Jellyfin's own setup wizard is done; null when Jellyfin can't be reached. */
export async function wizardDone(
  { fetchImpl = fetch, base = jellyfinUrl(), timeoutMs = 5000 }: { fetchImpl?: Fetch; base?: string; timeoutMs?: number } = {},
): Promise<boolean | null> {
  try {
    const res = await call(fetchImpl, `${base}/System/Info/Public`, { headers: { accept: "application/json" } }, timeoutMs);
    if (!res.ok) return null;
    const data = (await res.json()) as { StartupWizardCompleted?: unknown };
    return data.StartupWizardCompleted === true;
  } catch {
    return null;
  }
}
