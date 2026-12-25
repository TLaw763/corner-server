/**
 * Whether the download apps ask for a login (T-046, D-034): Sonarr, Radarr,
 * Prowlarr and qBittorrent. Off unless an admin turns it on in /admin; then
 * they ask everyone, the home network included. The apps themselves hold the
 * setting and the login, so it applies at once, is in their backups, and the
 * hub keeps no copy. Their API keys work either way: the hub, Seerr and
 * corner's setup steps never notice.
 *
 * qBittorrent's login stays corner's own (user admin), because Sonarr, Radarr
 * and corner sign in with it: it can be shown here, not changed.
 */
import { randomBytes } from "node:crypto";

export const SIGN_IN_APPS = ["sonarr", "radarr", "prowlarr", "qbittorrent"] as const;
export type SignInApp = (typeof SIGN_IN_APPS)[number];

const NAMES: Record<SignInApp, string> = { sonarr: "Sonarr", radarr: "Radarr", prowlarr: "Prowlarr", qbittorrent: "qBittorrent" };
const MODULES: Record<SignInApp, string> = { sonarr: "series", radarr: "movies", prowlarr: "downloads", qbittorrent: "downloads" };
export const QBIT_USER = "admin";
export const MIN_PASSWORD = 8;
export const MAX_FIELD = 128;

export interface AppSignIn {
  id: SignInApp;
  name: string;
  /** Asks everyone for a login; null when the app couldn't say. */
  on: boolean | null;
  /** The user name to sign in with, once there is one. */
  user: string | null;
  problem?: string;
}

/** Something the admin can be told as it is. */
export class SignInError extends Error {}

type Env = Record<string, string | undefined>;
export interface SignInEnv {
  fetchImpl: typeof fetch;
  env: Env;
  timeoutMs: number;
}

export function signInEnv(env: Env = process.env, fetchImpl: typeof fetch = fetch): SignInEnv {
  return { fetchImpl, env, timeoutMs: 8000 };
}

/** The apps whose module is turned on in hub.json. */
export function signInApps(moduleIds: string[]): SignInApp[] {
  return SIGN_IN_APPS.filter((app) => moduleIds.includes(MODULES[app]));
}

export function isSignInApp(id: unknown): id is SignInApp {
  return typeof id === "string" && (SIGN_IN_APPS as readonly string[]).includes(id);
}

/** What's wrong with a login someone typed, or null. */
export function loginProblem(username: unknown, password: unknown): string | null {
  if (typeof username !== "string" || !username.trim()) return "Type a user name.";
  if (typeof password !== "string" || password.trim().length < MIN_PASSWORD) return `The password needs at least ${MIN_PASSWORD} characters.`;
  if (username.length > MAX_FIELD || password.length > MAX_FIELD) return `At most ${MAX_FIELD} characters, please.`;
  return null;
}

async function call(e: SignInEnv, app: SignInApp, url: string, init: RequestInit): Promise<Response> {
  try {
    return await e.fetchImpl(url, { ...init, cache: "no-store", redirect: "manual", signal: AbortSignal.timeout(e.timeoutMs) });
  } catch {
    throw new SignInError(`${NAMES[app]} isn't answering.`);
  }
}

// ---------- Sonarr, Radarr, Prowlarr ----------

type ArrApp = Exclude<SignInApp, "qbittorrent">;
type HostConfig = Record<string, unknown>;

const ARR: Record<ArrApp, { url: string; urlVar: string; keyVar: string; api: string }> = {
  sonarr: { url: "http://sonarr:8989", urlVar: "SONARR_URL", keyVar: "SONARR_API_KEY", api: "v3" },
  radarr: { url: "http://radarr:7878", urlVar: "RADARR_URL", keyVar: "RADARR_API_KEY", api: "v3" },
  prowlarr: { url: "http://prowlarr:9696", urlVar: "PROWLARR_URL", keyVar: "PROWLARR_API_KEY", api: "v1" },
};
const OPEN_AT_HOME = "disabledForLocalAddresses";

async function hostConfig(e: SignInEnv, app: ArrApp, change?: HostConfig): Promise<HostConfig> {
  const { url, urlVar, keyVar, api } = ARR[app];
  const key = e.env[keyVar];
  if (!key) throw new SignInError(`The hub has no key for ${NAMES[app]}. On the server: corner up`);
  const base = `${(e.env[urlVar] || url).replace(/\/+$/, "")}/api/${api}/config/host`;
  const res = await call(e, app, change ? `${base}/${change.id}` : base, {
    method: change ? "PUT" : "GET",
    headers: { "x-api-key": key, ...(change ? { "content-type": "application/json" } : {}) },
    body: change ? JSON.stringify(change) : undefined,
  });
  // Never pass on what it says: a refused change can quote the login back.
  if (!res.ok) throw new SignInError(change ? `${NAMES[app]} refused the change (${res.status}).` : `${NAMES[app]} gave an unexpected answer (${res.status}).`);
  if (change) return change;
  const body: unknown = await res.json().catch(() => null);
  if (!body || typeof body !== "object" || typeof (body as HostConfig).authenticationRequired !== "string") {
    throw new SignInError(`${NAMES[app]} gave an unexpected answer.`);
  }
  return body as HostConfig;
}

function arrState(app: ArrApp, config: HostConfig): AppSignIn {
  const on = String(config.authenticationRequired).toLowerCase() !== OPEN_AT_HOME.toLowerCase();
  return { id: app, name: NAMES[app], on, user: typeof config.username === "string" && config.username ? config.username : null };
}

async function setArr(e: SignInEnv, app: ArrApp, login: { username: string; password: string } | null): Promise<AppSignIn> {
  const now = await hostConfig(e, app);
  const change: HostConfig = { ...now, authenticationRequired: login ? "enabled" : OPEN_AT_HOME };
  // The apps want a host list with sign-in off, and "*" isn't one to them. Their
  // containers set "*" (any name or address, compose.yml), which wins over this.
  change.allowedHosts = "localhost";
  if (login) {
    Object.assign(change, { username: login.username.trim(), password: login.password, passwordConfirmation: login.password });
  } else if (!now.username) {   // they also want a login to exist: one nobody knows
    const nobody = randomBytes(24).toString("hex");
    Object.assign(change, { username: "admin", password: nobody, passwordConfirmation: nobody });
  }   // else: the saved login goes back as it came (its hash), and stays
  await hostConfig(e, app, change);
  const state = arrState(app, await hostConfig(e, app));
  if (state.on !== Boolean(login)) throw new SignInError(`${NAMES[app]} took the change but didn't apply it.`);
  return state;
}

// ---------- qBittorrent ----------

const QBIT_FLAG = "bypass_auth_subnet_whitelist_enabled";

/** Signed in as corner, do something, sign out. */
async function withQbit<T>(e: SignInEnv, act: (ask: (path: string, form?: Record<string, string>) => Promise<Response>) => Promise<T>): Promise<T> {
  const password = e.env.QBIT_PASSWORD;
  if (!password) throw new SignInError("The hub has no login for qBittorrent. On the server: corner up");
  const base = `${(e.env.QBIT_URL || "http://qbittorrent:8080").replace(/\/+$/, "")}/api/v2`;
  let cookie = "";
  const ask = (path: string, form?: Record<string, string>) =>
    call(e, "qbittorrent", base + path, {
      method: form ? "POST" : "GET",
      headers: cookie ? { cookie } : {},
      body: form ? new URLSearchParams(form) : undefined,
    });
  const signedIn = await ask("/auth/login", { username: QBIT_USER, password });
  const said = (await signedIn.text().catch(() => "")).trim();
  if (!signedIn.ok || (said && said !== "Ok.")) {
    throw new SignInError(signedIn.status === 403 ? "qBittorrent has locked the hub out for an hour after wrong passwords." : "qBittorrent refused corner's login. On the server: corner up");
  }
  cookie = signedIn.headers.getSetCookie().map((c) => c.split(";")[0]).join("; ");
  try {
    return await act(ask);
  } finally {
    await ask("/auth/logout", {}).catch(() => undefined);
  }
}

async function qbitState(ask: (path: string) => Promise<Response>): Promise<AppSignIn> {
  const res = await ask("/app/preferences");
  const prefs = (res.ok ? await res.json().catch(() => null) : null) as Record<string, unknown> | null;
  if (typeof prefs?.[QBIT_FLAG] !== "boolean") throw new SignInError("qBittorrent gave an unexpected answer.");
  return { id: "qbittorrent", name: NAMES.qbittorrent, on: !prefs[QBIT_FLAG], user: QBIT_USER };
}

function setQbit(e: SignInEnv, on: boolean): Promise<AppSignIn> {
  return withQbit(e, async (ask) => {
    const res = await ask("/app/setPreferences", { json: JSON.stringify({ [QBIT_FLAG]: !on }) });
    if (!res.ok) throw new SignInError(`qBittorrent refused the change (${res.status}).`);
    const state = await qbitState(ask);
    if (state.on !== on) throw new SignInError("qBittorrent took the change but didn't apply it.");
    return state;
  });
}

// ---------- all of them ----------

/** Each app's state; one that doesn't answer says so and doesn't hide the others. */
export function readSignIn(e: SignInEnv, apps: SignInApp[]): Promise<AppSignIn[]> {
  return Promise.all(apps.map(async (app) => {
    try {
      return app === "qbittorrent" ? await withQbit(e, qbitState) : arrState(app, await hostConfig(e, app));
    } catch (err) {
      if (!(err instanceof SignInError)) throw err;
      return { id: app, name: NAMES[app], on: null, user: null, problem: err.message };
    }
  }));
}

/** Ask everyone for this login (qBittorrent: for corner's). */
export function turnOn(e: SignInEnv, app: SignInApp, login: { username: string; password: string }): Promise<AppSignIn> {
  return app === "qbittorrent" ? setQbit(e, true) : setArr(e, app, login);
}

/** No login from the home network. The saved one stays, for visitors from elsewhere. */
export function turnOff(e: SignInEnv, app: SignInApp): Promise<AppSignIn> {
  return app === "qbittorrent" ? setQbit(e, false) : setArr(e, app, null);
}
