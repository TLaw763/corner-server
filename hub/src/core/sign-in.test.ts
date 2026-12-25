import { describe, expect, it } from "vitest";
import { outcome, stateText } from "../app/admin/sign-in";
import { loginProblem, readSignIn, signInApps, signInEnv, turnOff, turnOn } from "./sign-in";

const KEYS = { SONARR_API_KEY: "sk", RADARR_API_KEY: "rk", PROWLARR_API_KEY: "pk", QBIT_PASSWORD: "qpw", QBIT_URL: "http://qbittorrent:18080/" };
const LOGIN = { username: " Sam ", password: "correct horse" };

/** Sonarr and friends as they are at our pinned versions, checks included. */
function apps(start: Record<string, unknown> = {}, prefs = { bypass_auth_subnet_whitelist_enabled: true }) {
  const host: Record<string, unknown> = { id: 1, authenticationMethod: "forms", authenticationRequired: "disabledForLocalAddresses", allowedHosts: "*", username: "", password: "", passwordConfirmation: "", logLevel: "info", ...start };
  const calls: { method: string; url: string; body: string }[] = [];
  let session = false;
  const fetchImpl = (async (input: string, init: RequestInit = {}) => {
    const url = String(input), method = init.method ?? "GET", body = String(init.body ?? "");
    calls.push({ method, url, body });
    const headers = new Headers(init.headers);
    if (url.startsWith("http://qbittorrent:18080/api/v2/")) {
      const path = url.split("/api/v2")[1];
      if (path === "/auth/login") {
        session = new URLSearchParams(body).get("password") === "qpw";
        return new Response(null, { status: session ? 204 : 401, headers: session ? { "set-cookie": "SID=abc; HttpOnly; path=/" } : {} });
      }
      if (!session || headers.get("cookie") !== "SID=abc") return new Response("Forbidden", { status: 403 });
      if (path === "/app/setPreferences") Object.assign(prefs, JSON.parse(new URLSearchParams(body).get("json")!));
      return path === "/app/preferences" ? Response.json(prefs) : new Response("");
    }
    if (!["sk", "rk", "pk"].includes(headers.get("x-api-key") ?? "")) return new Response("", { status: 401 });
    if (method === "GET") return Response.json(host);
    const sent = JSON.parse(body);
    const refused = !sent.username || !sent.password || sent.allowedHosts.includes("*") || (sent.password !== host.password && sent.password !== sent.passwordConfirmation);
    if (refused || !url.endsWith("/config/host/1")) return Response.json([{ errorMessage: `no: ${sent.password}` }], { status: 400 });
    Object.assign(host, { ...sent, allowedHosts: "*", passwordConfirmation: "", username: sent.username.toLowerCase(), password: sent.password === host.password ? sent.password : `hash(${sent.password})` });
    return Response.json(1, { status: 202 });
  }) as typeof fetch;
  return { e: signInEnv(KEYS, fetchImpl), host, prefs, calls };
}

describe("signInApps", () => {
  it("lists the apps of the modules that are on", () => {
    expect(signInApps(["series", "anime"])).toEqual(["sonarr"]);
    expect(signInApps(["downloads", "movies"])).toEqual(["radarr", "prowlarr", "qbittorrent"]);
    expect(signInApps(["core"])).toEqual([]);
  });
});

describe("loginProblem", () => {
  it("wants a name and a password that isn't short or blank", () => {
    expect(loginProblem("sam", "correct horse")).toBeNull();
    for (const [u, p] of [["", "correct horse"], ["sam", "short"], ["sam", " ".repeat(12)], ["sam", undefined], [{}, "correct horse"], ["sam", "x".repeat(200)]]) {
      expect(loginProblem(u, p)).toBeTypeOf("string");
    }
  });
});

describe("Sonarr, Radarr, Prowlarr", () => {
  it("turns on with the login, and changes nothing else", async () => {
    const { e, host } = apps();
    expect(await turnOn(e, "sonarr", LOGIN)).toEqual({ id: "sonarr", name: "Sonarr", on: true, user: "sam" });
    expect(host).toMatchObject({ authenticationRequired: "enabled", password: "hash(correct horse)", logLevel: "info", authenticationMethod: "forms" });
  });

  it("turns off and keeps the saved login", async () => {
    const { e, host } = apps({ authenticationRequired: "enabled", username: "sam", password: "hash(x)" });
    expect(await turnOff(e, "radarr")).toMatchObject({ on: false, user: "sam" });
    expect(host).toMatchObject({ authenticationRequired: "disabledForLocalAddresses", password: "hash(x)" });
  });

  it("turns off an app that has no login yet, with one nobody knows", async () => {
    const { e, host } = apps({ authenticationRequired: "enabled" });
    expect(await turnOff(e, "prowlarr")).toMatchObject({ on: false });
    expect(String(host.password)).toMatch(/^hash\([0-9a-f]{48}\)$/);
  });

  it("asks Prowlarr on its own API version", async () => {
    const { e, calls } = apps();
    await turnOn(e, "prowlarr", LOGIN);
    expect(calls.map((c) => `${c.method} ${c.url}`)).toEqual(["GET http://prowlarr:9696/api/v1/config/host", "PUT http://prowlarr:9696/api/v1/config/host/1", "GET http://prowlarr:9696/api/v1/config/host"]);
  });

  it("a refused change never repeats the password", async () => {
    const { e, host } = apps();
    host.id = 2;
    await expect(turnOn(e, "sonarr", LOGIN)).rejects.toThrow("Sonarr refused the change (400).");
  });
});

describe("qBittorrent", () => {
  it("switches the home network's bypass only, and signs out", async () => {
    const { e, prefs, calls } = apps();
    expect(await turnOn(e, "qbittorrent", { username: "", password: "" })).toEqual({ id: "qbittorrent", name: "qBittorrent", on: true, user: "admin" });
    expect(prefs.bypass_auth_subnet_whitelist_enabled).toBe(false);
    expect(calls.at(-1)!.url).toMatch(/\/auth\/logout$/);
    expect(await turnOff(e, "qbittorrent")).toMatchObject({ on: false });
  });
});

describe("readSignIn", () => {
  it("one app's trouble doesn't hide the others", async () => {
    const { e } = apps();
    e.env = { ...KEYS, RADARR_API_KEY: "", QBIT_PASSWORD: "old" };
    const got = await readSignIn(e, ["sonarr", "radarr", "qbittorrent"]);
    expect(got.map((a) => a.on)).toEqual([false, null, null]);
    expect(got[1].problem).toContain("no key for Radarr");
    expect(got[2].problem).toContain("refused corner's login");
  });

  it("an app that's down says so", async () => {
    const got = await readSignIn(signInEnv(KEYS, (async () => { throw new TypeError("fetch failed"); }) as typeof fetch), ["sonarr", "qbittorrent"]);
    expect(got.map((a) => a.problem)).toEqual(["Sonarr isn't answering.", "qBittorrent isn't answering."]);
  });
});

describe("the admin section's words", () => {
  it("says what each state means", () => {
    expect(stateText({ id: "sonarr", name: "Sonarr", on: false, user: "sam" })).toBe("No login needed at home");
    expect(stateText({ id: "sonarr", name: "Sonarr", on: true, user: "sam" })).toBe("Asks for a login: sam");
    expect(stateText({ id: "sonarr", name: "Sonarr", on: null, user: null, problem: "Sonarr isn't answering." })).toBe("Sonarr isn't answering.");
  });
  it("sums up several apps, failures included", () => {
    expect(outcome(["Sonarr", "Radarr"], [], true)).toEqual({ text: "Sonarr, Radarr: sign-in is on.", error: false });
    expect(outcome(["Sonarr"], ["Radarr isn't answering."], false)).toEqual({ text: "Sonarr: no login needed at home. Radarr isn't answering.", error: true });
  });
});
