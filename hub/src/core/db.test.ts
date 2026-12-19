import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { DatabaseSync } from "node:sqlite";
import { afterEach, describe, expect, it } from "vitest";
import { migrate, openDb, ordered } from "./db";
import type { Migration } from "./migrations";

const dirs: string[] = [];
function tmp(): string {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "corner-db-"));
  dirs.push(dir);
  return dir;
}
afterEach(() => {
  for (const d of dirs.splice(0)) fs.rmSync(d, { recursive: true, force: true });
});

const m = (module: string, version: number, sql = "SELECT 1;"): Migration => ({ module, version, name: `${module}-${version}`, sql });

describe("ordered", () => {
  it("puts core first, then modules by id, versions ascending", () => {
    const out = ordered([m("tv", 1), m("core", 2), m("arr", 1), m("core", 1), m("tv", 2)]);
    expect(out.map((x) => `${x.module}/${x.version}`)).toEqual(["core/1", "core/2", "arr/1", "tv/1", "tv/2"]);
  });
  it("refuses gaps and repeats", () => {
    expect(() => ordered([m("core", 1), m("core", 3)])).toThrow(/numbered 1, 2, 3/);
    expect(() => ordered([m("core", 1), m("core", 1)])).toThrow(/numbered/);
  });
  it("refuses a module name that isn't an id", () => {
    expect(() => ordered([m("../x", 1)])).toThrow(/isn't a module id/);
  });
});

describe("migrate", () => {
  it("applies each migration once", () => {
    const db = new DatabaseSync(":memory:");
    const list = [m("core", 1, "CREATE TABLE a (x);"), m("core", 2, "CREATE TABLE b (x);")];
    expect(migrate(db, list)).toEqual(["core/1 core-1", "core/2 core-2"]);
    expect(migrate(db, list)).toEqual([]);
    expect(migrate(db, [...list, m("core", 3, "CREATE TABLE c (x);")])).toEqual(["core/3 core-3"]);
  });
  it("rolls a failed migration back and stops", () => {
    const db = new DatabaseSync(":memory:");
    const list = [m("core", 1, "CREATE TABLE a (x);"), m("core", 2, "CREATE TABLE b (x); INSERT INTO nope VALUES (1);"), m("core", 3, "CREATE TABLE c (x);")];
    expect(() => migrate(db, list)).toThrow(/migration core\/2 \(core-2\) failed/);
    const tables = (db.prepare("SELECT name FROM sqlite_master WHERE type = 'table'").all() as { name: string }[]).map((r) => r.name);
    expect(tables).toContain("a");
    expect(tables).not.toContain("b"); // rolled back
    expect(tables).not.toContain("c"); // never reached
    expect(db.prepare("SELECT count(*) AS n FROM schema_migrations").get()).toEqual(expect.objectContaining({ n: 1 }));
  });
});

describe("openDb", () => {
  it("creates hub.db with the sessions table", () => {
    const dir = tmp();
    const { db, applied } = openDb(dir);
    expect(applied).toEqual(["core/1 sessions", "core/2 themes"]);
    expect(fs.existsSync(path.join(dir, "hub.db"))).toBe(true);
    db.close();
    expect(openDb(dir).applied).toEqual([]);
  });
  it("accepts Clarence's existing sessions table and keeps its rows (D-010)", () => {
    const dir = tmp();
    const clarence = new DatabaseSync(path.join(dir, "hub.db"));
    clarence.exec(`CREATE TABLE sessions (
      token_hash TEXT PRIMARY KEY, jf_user_id TEXT NOT NULL, name TEXT NOT NULL, is_admin INTEGER NOT NULL,
      seerr_user_id INTEGER, created_at INTEGER NOT NULL, expires_at INTEGER NOT NULL)`);
    clarence.prepare("INSERT INTO sessions VALUES ('h', 'u', 'Sam', 1, 3, 1, ?)").run(Date.now() + 60_000);
    clarence.close();
    const { db, applied } = openDb(dir);
    expect(applied).toEqual(["core/1 sessions", "core/2 themes"]);
    expect(db.prepare("SELECT name, seerr_user_id FROM sessions").get()).toEqual(expect.objectContaining({ name: "Sam", seerr_user_id: 3 }));
  });
  it("removes expired sessions on open", () => {
    const dir = tmp();
    const { db } = openDb(dir);
    db.prepare("INSERT INTO sessions VALUES ('old', 'u', 'Sam', 0, NULL, 1, 2)").run();
    db.close();
    expect(openDb(dir).db.prepare("SELECT count(*) AS n FROM sessions").get()).toEqual(expect.objectContaining({ n: 0 }));
  });
});
