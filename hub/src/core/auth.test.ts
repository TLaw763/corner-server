import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { afterEach, describe, expect, it } from "vitest";
import {
  SESSION_TTL_MS,
  clearedCookie,
  createSession,
  deleteSession,
  hashToken,
  readSession,
  sessionCookie,
  sessionKey,
  tokenFromCookies,
} from "./auth";
import { openDb } from "./db";

const dirs: string[] = [];
function tmp(): string {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "corner-auth-"));
  dirs.push(dir);
  return dir;
}
afterEach(() => {
  for (const d of dirs.splice(0)) fs.rmSync(d, { recursive: true, force: true });
});

const sam = { id: "jf-1", name: "Sam", isAdmin: true };

describe("sessionKey", () => {
  it("is made once, owner-only, and read back the same", () => {
    const dir = tmp();
    const a = sessionKey(dir);
    expect(a).toHaveLength(32);
    expect(fs.statSync(path.join(dir, "session.key")).mode & 0o777).toBe(0o600);
    expect(sessionKey(dir).equals(a)).toBe(true);
  });
  it("refuses a damaged key file", () => {
    const dir = tmp();
    fs.writeFileSync(path.join(dir, "session.key"), "nope");
    expect(() => sessionKey(dir)).toThrow(/damaged/);
  });
});

describe("sessions", () => {
  function setup() {
    const dir = tmp();
    return { db: openDb(dir).db, key: sessionKey(dir) };
  }
  it("round-trips a user, storing only a keyed hash of the token", () => {
    const { db, key } = setup();
    const { token, expiresAt } = createSession(db, key, sam, 1000);
    expect(token).toMatch(/^[0-9a-f]{64}$/);
    expect(expiresAt).toBe(1000 + SESSION_TTL_MS);
    expect(readSession(db, key, token, 2000)).toEqual(sam);
    const row = db.prepare("SELECT token_hash FROM sessions").get() as { token_hash: string };
    expect(row.token_hash).toBe(hashToken(key, token));
    expect(row.token_hash).not.toContain(token);
  });
  it("doesn't accept a token under another key (a copied hub.db is useless)", () => {
    const { db, key } = setup();
    const { token } = createSession(db, key, sam);
    expect(readSession(db, Buffer.alloc(32, 1), token)).toBeNull();
  });
  it("expires, and removes the expired row", () => {
    const { db, key } = setup();
    const { token, expiresAt } = createSession(db, key, sam, 0);
    expect(readSession(db, key, token, expiresAt + 1)).toBeNull();
    expect(db.prepare("SELECT count(*) AS n FROM sessions").get()).toEqual(expect.objectContaining({ n: 0 }));
  });
  it("ignores missing and malformed tokens", () => {
    const { db, key } = setup();
    for (const t of [undefined, null, "", "x", "Z".repeat(64), "' OR 1=1 --"]) expect(readSession(db, key, t)).toBeNull();
  });
  it("sign-out deletes the session", () => {
    const { db, key } = setup();
    const { token } = createSession(db, key, sam);
    deleteSession(db, key, token);
    expect(readSession(db, key, token)).toBeNull();
  });
});

describe("cookies", () => {
  it("finds the token among other cookies", () => {
    expect(tokenFromCookies("a=1; corner_session=abc; b=2")).toBe("abc");
    expect(tokenFromCookies("corner_sessionx=abc")).toBeNull();
    expect(tokenFromCookies(null)).toBeNull();
  });
  it("sets an httpOnly, SameSite=Lax cookie for the whole hub", () => {
    const c = sessionCookie("t", Date.UTC(2027, 0, 1));
    expect(c).toMatch(/^corner_session=t; Path=\/; HttpOnly; SameSite=Lax; Expires=Fri, 01 Jan 2027/);
    expect(clearedCookie()).toContain("Max-Age=0");
  });
});
