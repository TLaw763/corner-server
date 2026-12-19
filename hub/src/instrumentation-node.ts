/**
 * Runs once when the hub starts (T-022): open the database and apply its
 * migrations, and make the session key. If either fails, the hub stops with
 * one clear line instead of serving on a half-migrated database.
 */
import { sessionKey } from "./core/auth";
import { openDb, stateDir } from "./core/db";

try {
  const { db, applied } = openDb();
  sessionKey(stateDir());
  db.close();
  for (const line of applied) console.log(`hub database: applied ${line}`);
} catch (err) {
  console.error(`hub can't start: its database in ${stateDir()}: ${(err as Error).message}`);
  process.exit(1);
}
