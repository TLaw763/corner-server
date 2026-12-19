/**
 * Database migrations (T-022). Numbered per module and never edited once
 * released: a change is a new migration. Kept as strings in code, not .sql
 * files, so the standalone build ships them without extra tracing.
 *
 * core/1 is Clarence's `sessions` table column for column (D-010), and uses
 * IF NOT EXISTS, so adopting Clarence's hub.db later finds it already there.
 */

export interface Migration {
  /** "core" or a module id. */
  module: string;
  /** 1, 2, 3, … per module, no gaps. */
  version: number;
  name: string;
  sql: string;
}

export const CORE_MIGRATIONS: Migration[] = [
  {
    module: "core",
    version: 1,
    name: "sessions",
    sql: `
      CREATE TABLE IF NOT EXISTS sessions (
        token_hash     TEXT PRIMARY KEY,
        jf_user_id     TEXT NOT NULL,
        name           TEXT NOT NULL,
        is_admin       INTEGER NOT NULL,
        seerr_user_id  INTEGER,
        created_at     INTEGER NOT NULL,
        expires_at     INTEGER NOT NULL
      );
      CREATE INDEX IF NOT EXISTS sessions_expires_at ON sessions (expires_at);
    `,
  },
  {
    module: "core",
    version: 2,
    name: "themes",
    sql: `
      -- Themes made or imported in /admin (T-023 step 3); built-in ones live in the image.
      CREATE TABLE themes (
        id          TEXT PRIMARY KEY,
        json        TEXT NOT NULL,
        created_at  INTEGER NOT NULL,
        updated_at  INTEGER NOT NULL
      );
      -- Install-wide hub settings, e.g. key 'theme' = the active theme's id.
      CREATE TABLE settings (
        key    TEXT PRIMARY KEY,
        value  TEXT NOT NULL
      );
    `,
  },
];
