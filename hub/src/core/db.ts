/**
 * The hub's own database (T-022): one SQLite file in its state folder,
 * `/state/hub.db` (HUB_STATE), the only folder the hub can write (T-017).
 */
import fs from "node:fs";
import path from "node:path";
import { DatabaseSync } from "node:sqlite";
import { CORE_MIGRATIONS, type Migration } from "./migrations";

export function stateDir(): string {
  return process.env.HUB_STATE || "/state";
}

/** Migrations in the order they run: core first, then modules by id; versions ascending. */
export function ordered(migrations: Migration[]): Migration[] {
  const byModule = new Map<string, Migration[]>();
  for (const m of migrations) {
    if (!/^[a-z][a-z0-9-]*$/.test(m.module)) throw new Error(`migration module '${m.module}' isn't a module id`);
    byModule.set(m.module, [...(byModule.get(m.module) ?? []), m]);
  }
  const modules = [...byModule.keys()].sort((a, b) => (a === "core" ? -1 : b === "core" ? 1 : a.localeCompare(b)));
  const out: Migration[] = [];
  for (const id of modules) {
    const list = byModule.get(id)!.sort((a, b) => a.version - b.version);
    list.forEach((m, i) => {
      if (m.version !== i + 1) throw new Error(`migrations of '${id}' must be numbered 1, 2, 3… (found ${m.version} at place ${i + 1})`);
    });
    out.push(...list);
  }
  return out;
}

/**
 * Apply every migration not applied yet, each in its own transaction.
 * Returns the ones applied now. A failure rolls that migration back and
 * throws: the hub must not run on a half-migrated database.
 */
export function migrate(db: DatabaseSync, migrations: Migration[] = CORE_MIGRATIONS, now = Date.now()): string[] {
  db.exec(`CREATE TABLE IF NOT EXISTS schema_migrations (
    module      TEXT NOT NULL,
    version     INTEGER NOT NULL,
    name        TEXT NOT NULL,
    applied_at  INTEGER NOT NULL,
    PRIMARY KEY (module, version)
  )`);
  const rows = db.prepare("SELECT module, version FROM schema_migrations").all() as { module: string; version: number }[];
  const done = new Set(rows.map((r) => `${r.module}/${r.version}`));
  const applied: string[] = [];
  for (const m of ordered(migrations)) {
    const key = `${m.module}/${m.version}`;
    if (done.has(key)) continue;
    db.exec("BEGIN");
    try {
      db.exec(m.sql);
      db.prepare("INSERT INTO schema_migrations (module, version, name, applied_at) VALUES (?, ?, ?, ?)").run(
        m.module, m.version, m.name, now,
      );
      db.exec("COMMIT");
    } catch (err) {
      db.exec("ROLLBACK");
      throw new Error(`migration ${key} (${m.name}) failed: ${(err as Error).message}`);
    }
    applied.push(`${key} ${m.name}`);
  }
  return applied;
}

/** Open (and create, then migrate) the database in `dir`. */
export function openDb(dir: string = stateDir(), migrations: Migration[] = CORE_MIGRATIONS): { db: DatabaseSync; applied: string[] } {
  fs.mkdirSync(dir, { recursive: true });
  const db = new DatabaseSync(path.join(dir, "hub.db"));
  db.exec("PRAGMA journal_mode = WAL; PRAGMA busy_timeout = 5000; PRAGMA foreign_keys = ON;");
  const applied = migrate(db, migrations);
  db.prepare("DELETE FROM sessions WHERE expires_at < ?").run(Date.now());
  return { db, applied };
}

let shared: DatabaseSync | null = null;

/** The hub's database, opened once per server process. */
export function getDb(): DatabaseSync {
  if (!shared) shared = openDb().db;
  return shared;
}
