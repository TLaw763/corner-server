import { describe, expect, it } from "vitest";
import { authenticate, wizardDone } from "./jellyfin";

type Call = { url: string; init: RequestInit };
function fake(responses: Record<string, () => Response>) {
  const calls: Call[] = [];
  const fetchImpl = (async (url: string | URL, init: RequestInit = {}) => {
    calls.push({ url: String(url), init });
    const path = new URL(String(url)).pathname;
    const make = responses[path];
    if (!make) throw new TypeError("fetch failed");
    return make();
  }) as typeof fetch;
  return { calls, fetchImpl, base: "http://jf:8096" };
}

const okUser = (admin: boolean) => () =>
  Response.json({ User: { Id: "u1", Name: "Sam", Policy: { IsAdministrator: admin } }, AccessToken: "tok" });

describe("authenticate", () => {
  it("returns the user, admin from Jellyfin's policy, and ends Jellyfin's own session", async () => {
    const f = fake({ "/Users/AuthenticateByName": okUser(true), "/Sessions/Logout": () => new Response(null, { status: 204 }) });
    expect(await authenticate("Sam", "pw", f)).toEqual({ ok: true, user: { id: "u1", name: "Sam", isAdmin: true } });
    const body = JSON.parse(String(f.calls[0].init.body));
    expect(body).toEqual({ Username: "Sam", Pw: "pw" });
    expect(f.calls[1].url).toBe("http://jf:8096/Sessions/Logout");
    expect(String((f.calls[1].init.headers as Record<string, string>).authorization)).toContain('Token="tok"');
  });
  it("non-admins aren't admins", async () => {
    const f = fake({ "/Users/AuthenticateByName": okUser(false) });
    expect(await authenticate("Sam", "pw", f)).toEqual({ ok: true, user: { id: "u1", name: "Sam", isAdmin: false } });
  });
  it("401 is a wrong password", async () => {
    const f = fake({ "/Users/AuthenticateByName": () => new Response("", { status: 401 }) });
    expect(await authenticate("Sam", "x", f)).toEqual({ ok: false, reason: "wrong" });
  });
  it("down, 500 or a strange answer is 'unreachable', never a sign-in", async () => {
    expect(await authenticate("Sam", "x", fake({}))).toEqual({ ok: false, reason: "unreachable" });
    expect(await authenticate("Sam", "x", fake({ "/Users/AuthenticateByName": () => new Response("", { status: 500 }) }))).toEqual({ ok: false, reason: "unreachable" });
    expect(await authenticate("Sam", "x", fake({ "/Users/AuthenticateByName": () => Response.json({ User: {} }) }))).toEqual({ ok: false, reason: "unreachable" });
    expect(await authenticate("Sam", "x", fake({ "/Users/AuthenticateByName": () => new Response("not json") }))).toEqual({ ok: false, reason: "unreachable" });
  });
  it("a sign-in still works if ending Jellyfin's session fails", async () => {
    const f = fake({ "/Users/AuthenticateByName": okUser(false) }); // Logout throws
    expect((await authenticate("Sam", "pw", f)).ok).toBe(true);
  });
});

describe("wizardDone", () => {
  it("reads StartupWizardCompleted, null when unreachable", async () => {
    expect(await wizardDone(fake({ "/System/Info/Public": () => Response.json({ StartupWizardCompleted: true }) }))).toBe(true);
    expect(await wizardDone(fake({ "/System/Info/Public": () => Response.json({ StartupWizardCompleted: false }) }))).toBe(false);
    expect(await wizardDone(fake({}))).toBeNull();
  });
});
