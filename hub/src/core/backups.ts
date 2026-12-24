/**
 * The install's backups, as /admin shows them (T-042). `corner backup` writes
 * backups.json next to hub.json: when the last good one was made, its size and
 * how many there are. The hub can't see the backups themselves.
 */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { configPath } from "./config";

export const BACKUPS_SCHEMA = 1;
/** Older than this is worth a warning (the same as `corner doctor`). */
const OLD_HOURS = 48;

export interface BackupsView {
  /** When the last good backup was made (ISO), or null when there is none. */
  made: string | null;
  size: string;
  count: number;
  /** Plain sentences on what needs a look; none when all is well. */
  warnings: string[];
}

export function humanSize(bytes: number): string {
  const gb = bytes / 1024 ** 3;
  return gb >= 1 ? `${gb.toFixed(1)} GB` : `${Math.max(1, Math.round(bytes / 1024 ** 2))} MB`;
}

/** Null when the text isn't a backups.json this hub reads. */
export function backupsView(text: string, now: Date): BackupsView | null {
  let data: Record<string, unknown>;
  try {
    data = JSON.parse(text) as Record<string, unknown>;
  } catch {
    return null;
  }
  if (typeof data !== "object" || data === null || data.schema !== BACKUPS_SCHEMA) return null;
  const last = data.last as { made?: unknown; bytes?: unknown; notes?: unknown } | null;
  const at = typeof last?.made === "string" ? Date.parse(last.made) : NaN;
  const known = !Number.isNaN(at);
  const warnings: string[] = [];
  if (!known) warnings.push("There is no backup yet.");
  else if (now.getTime() - at > OLD_HOURS * 3_600_000) warnings.push(`The last backup is more than ${OLD_HOURS} hours old.`);
  if (data.nightly !== true) warnings.push("The nightly backup is off.");
  if (known && typeof last?.notes === "number" && last.notes > 0) warnings.push("The last backup left something out, or couldn't check all of it.");
  if (known && data.elsewhere !== true) warnings.push("Backups are only on this server: they are lost if its disk fails.");
  return {
    made: known ? new Date(at).toISOString() : null,
    size: known && typeof last?.bytes === "number" ? humanSize(last.bytes) : "",
    count: typeof data.count === "number" ? data.count : 0,
    warnings,
  };
}

/** The install's backups, or null when corner hasn't written about them (an older corner). */
export function loadBackups(path = join(dirname(configPath()), "backups.json"), now = new Date()): BackupsView | null {
  try {
    return backupsView(readFileSync(/*turbopackIgnore: true*/ path, "utf8"), now);
  } catch {
    return null;
  }
}
