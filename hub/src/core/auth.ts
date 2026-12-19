/**
 * Sessions (T-022). The browser holds a random token in an httpOnly cookie;
 * the database keeps only an HMAC of it, keyed with a secret made on the
 * hub's first start (`session.key` in the state folder). So a copy of
 * hub.db alone can't be used to sign in, and no secret goes in .env or
 * hub.json. Pure functions: the routes pass the database and key in.
 */
import { createHmac, randomBytes } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import type { DatabaseSync } from "node:sqlite";

export const SESSION_COOKIE = "corner_session";
export const SESSION_TTL_MS = 90 * 24 * 60 * 60 * 1000; // as Clarence: home network, TVs shouldn't keep asking

export interface User {
  /** Jellyfin user id. */
  id: string;
  name: string;
  isAdmin: boolean;
}

/** The session key in `dir`, made (owner-only) the first time. */
export function sessionKey(dir: string): Buffer {
  const file = path.join(dir, "session.key");
  try {
    fs.writeFileSync(file, randomBytes(32).toString("hex") + "\n", { mode: 0o600, flag: "wx" });
  } catch (err) {
    if ((err as NodeJS.ErrnoException).code !== "EEXIST") throw err;
  }
  const hex = fs.readFileSync(file, "utf8").trim();
  if (!/^[0-9a-f]{64}$/.test(hex)) throw new Error(`${file} is damaged: delete it (everyone signs in again)`);
  return Buffer.from(hex, "hex");
}

const TOKEN = /^[0-9a-f]{64}$/;

export function hashToken(key: Buffer, token: string): string {
  return createHmac("sha256", key).update(token).digest("hex");
}

export function createSession(db: DatabaseSync, key: Buffer, user: User, now = Date.now()): { token: string; expiresAt: number } {
  const token = randomBytes(32).toString("hex");
  const expiresAt = now + SESSION_TTL_MS;
  db.prepare(
    `INSERT INTO sessions (token_hash, jf_user_id, name, is_admin, seerr_user_id, created_at, expires_at)
     VALUES (?, ?, ?, ?, NULL, ?, ?)`,
  ).run(hashToken(key, token), user.id, user.name, user.isAdmin ? 1 : 0, now, expiresAt);
  return { token, expiresAt };
}

/** The signed-in user for a token, or null (unknown, malformed or expired; an expired one is removed). */
export function readSession(db: DatabaseSync, key: Buffer, token: string | undefined | null, now = Date.now()): User | null {
  if (!token || !TOKEN.test(token)) return null;
  const hash = hashToken(key, token);
  const row = db
    .prepare("SELECT jf_user_id, name, is_admin, expires_at FROM sessions WHERE token_hash = ?")
    .get(hash) as { jf_user_id: string; name: string; is_admin: number; expires_at: number } | undefined;
  if (!row) return null;
  if (row.expires_at < now) {
    db.prepare("DELETE FROM sessions WHERE token_hash = ?").run(hash);
    return null;
  }
  return { id: row.jf_user_id, name: row.name, isAdmin: row.is_admin === 1 };
}

export function deleteSession(db: DatabaseSync, key: Buffer, token: string | undefined | null): void {
  if (!token || !TOKEN.test(token)) return;
  db.prepare("DELETE FROM sessions WHERE token_hash = ?").run(hashToken(key, token));
}

/** The session token from a Cookie header. */
export function tokenFromCookies(header: string | null): string | null {
  for (const part of (header ?? "").split(";")) {
    const at = part.indexOf("=");
    if (at > 0 && part.slice(0, at).trim() === SESSION_COOKIE) return part.slice(at + 1).trim();
  }
  return null;
}

// Not `Secure`: installs are plain HTTP on the home network for now (as on
// Clarence); HTTPS comes later with Tailscale.
export function sessionCookie(token: string, expiresAt: number): string {
  return `${SESSION_COOKIE}=${token}; Path=/; HttpOnly; SameSite=Lax; Expires=${new Date(expiresAt).toUTCString()}`;
}

export function clearedCookie(): string {
  return `${SESSION_COOKIE}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0`;
}
