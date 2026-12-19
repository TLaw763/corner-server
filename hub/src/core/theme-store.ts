/**
 * Where the install's themes live (T-023 step 3): built-in ones in the image,
 * custom ones (made or imported in /admin) in the hub database, and the active
 * theme's id in `settings`. Every stored theme is checked again when read, so
 * a hand-edited row can't put anything but plain values into the CSS.
 */
import type { DatabaseSync } from "node:sqlite";
import { BUILTIN_THEMES, DEFAULT_THEME_ID, parseTheme, type Theme } from "./theme";

/** Enough for any household; keeps the list and the database small. */
export const MAX_CUSTOM_THEMES = 50;
const ACTIVE_KEY = "theme";

export interface ThemeEntry {
  theme: Theme;
  builtin: boolean;
}

export type SaveResult =
  | { ok: true; theme: Theme; created: boolean }
  | { ok: false; status: 400 | 409; problems: string[] };

function builtinIds(): Set<string> {
  return new Set(BUILTIN_THEMES.map((t) => t.id));
}

function readCustom(db: DatabaseSync, id: string): Theme | null {
  // A row saved before a built-in theme took its id is shadowed: never listed or served.
  if (builtinIds().has(id)) return null;
  const row = db.prepare("SELECT json FROM themes WHERE id = ?").get(id) as { json: string } | undefined;
  if (!row) return null;
  try {
    const parsed = parseTheme(JSON.parse(row.json));
    // The row's key wins: a theme is only ever found under its own id.
    return parsed.theme && parsed.theme.id === id ? parsed.theme : null;
  } catch {
    return null;
  }
}

/** Built-in themes first (image order), then custom ones by name. Broken rows are left out. */
export function listThemes(db: DatabaseSync): ThemeEntry[] {
  const custom = (db.prepare("SELECT id FROM themes").all() as { id: string }[])
    .map((r) => readCustom(db, r.id))
    .filter((t): t is Theme => t !== null)
    .sort((a, b) => a.name.localeCompare(b.name) || a.id.localeCompare(b.id));
  return [
    ...BUILTIN_THEMES.map((theme) => ({ theme, builtin: true })),
    ...custom.map((theme) => ({ theme, builtin: false })),
  ];
}

export function getTheme(db: DatabaseSync, id: string): ThemeEntry | null {
  const builtin = BUILTIN_THEMES.find((t) => t.id === id);
  if (builtin) return { theme: builtin, builtin: true };
  const custom = readCustom(db, id);
  return custom ? { theme: custom, builtin: false } : null;
}

/** The install's theme: the one picked in /admin, or the default if none was or it's gone. */
export function activeTheme(db: DatabaseSync): Theme {
  const row = db.prepare("SELECT value FROM settings WHERE key = ?").get(ACTIVE_KEY) as { value: string } | undefined;
  const picked = row ? getTheme(db, row.value) : null;
  return picked?.theme ?? BUILTIN_THEMES.find((t) => t.id === DEFAULT_THEME_ID)!;
}

export function activeThemeId(db: DatabaseSync): string {
  return activeTheme(db).id;
}

export function setActiveTheme(db: DatabaseSync, id: string): boolean {
  if (!getTheme(db, id)) return false;
  db.prepare("INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT (key) DO UPDATE SET value = excluded.value").run(ACTIVE_KEY, id);
  return true;
}

/**
 * Save a custom theme (create, import or edit). Built-in ids are taken.
 * `replace`: overwrite a custom theme with the same id (editing); without it,
 * a clash is a 409 so an import never silently replaces a theme.
 */
export function saveTheme(db: DatabaseSync, data: unknown, { replace = false, now = Date.now() } = {}): SaveResult {
  const parsed = parseTheme(data);
  if (!parsed.theme) return { ok: false, status: 400, problems: parsed.problems };
  const theme = parsed.theme;
  if (builtinIds().has(theme.id)) {
    return { ok: false, status: 409, problems: [`"${theme.id}" is a built-in theme; save yours under another id`] };
  }
  // Only rows that still pass the check count. A row a later hub refuses is
  // hidden everywhere, so it mustn't block its id or the limit: saving over
  // it replaces it.
  const exists = readCustom(db, theme.id) !== null;
  if (exists && !replace) return { ok: false, status: 409, problems: [`a theme with id "${theme.id}" already exists`] };
  if (!exists && listThemes(db).filter((e) => !e.builtin).length >= MAX_CUSTOM_THEMES) {
    return { ok: false, status: 409, problems: [`there are already ${MAX_CUSTOM_THEMES} custom themes; delete one first`] };
  }
  const json = JSON.stringify(theme);
  db.prepare(`INSERT INTO themes (id, json, created_at, updated_at) VALUES (?, ?, ?, ?)
              ON CONFLICT (id) DO UPDATE SET json = excluded.json, updated_at = excluded.updated_at`).run(theme.id, json, now, now);
  return { ok: true, theme, created: !exists };
}

/** Delete a custom theme. If it was active, the install goes back to the default. */
export function deleteTheme(db: DatabaseSync, id: string): "deleted" | "builtin" | "missing" {
  if (builtinIds().has(id)) return "builtin";
  const { changes } = db.prepare("DELETE FROM themes WHERE id = ?").run(id);
  if (!changes) return "missing";
  db.prepare("DELETE FROM settings WHERE key = ? AND value = ?").run(ACTIVE_KEY, id);
  return "deleted";
}

/** A theme as a file to share or import elsewhere (the start of theme packs, D-015). */
export function exportTheme(theme: Theme): string {
  return JSON.stringify(theme, null, 2) + "\n";
}
