import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { backupsView, humanSize, loadBackups } from "./backups";

const now = new Date("2026-12-24T12:00:00Z");
const file = (over: object = {}) => JSON.stringify({
  schema: 1, count: 3, nightly: true, elsewhere: true,
  last: { made: "2026-12-24T02:15:00+00:00", bytes: 50 * 1024 ** 2, notes: 0 }, ...over,
});

describe("backups on the admin page (T-042)", () => {
  it("all well: when, how big, how many, nothing to warn about", () => {
    expect(backupsView(file(), now)).toEqual({ made: "2026-12-24T02:15:00.000Z", size: "50 MB", count: 3, warnings: [] });
  });

  it("warns when it is old, off, incomplete or only here", () => {
    const view = backupsView(file({
      nightly: false, elsewhere: false, last: { made: "2026-12-22T02:15:00+00:00", bytes: 1, notes: 2 },
    }), now)!;
    expect(view.warnings).toHaveLength(4);
    expect(view.warnings.join(" ")).toMatch(/48 hours.*nightly.*left something out.*only on this server/);
  });

  it("no backup yet says only that", () => {
    const view = backupsView(file({ count: 0, last: null, elsewhere: false }), now)!;
    expect(view).toMatchObject({ made: null, size: "", warnings: ["There is no backup yet."] });
  });

  it("a file it can't read is left out, never an error", () => {
    for (const text of ["", "null", "[]", "{", '{"schema":2}']) expect(backupsView(text, now)).toBeNull();
    expect(backupsView(file({ last: { made: "yesterday" } }), now)!.made).toBeNull();
    const dir = mkdtempSync(join(tmpdir(), "backups-"));
    try {
      expect(loadBackups(join(dir, "backups.json"), now)).toBeNull();
      writeFileSync(join(dir, "backups.json"), file());
      expect(loadBackups(join(dir, "backups.json"), now)!.count).toBe(3);
    } finally {
      rmSync(dir, { recursive: true });
    }
  });

  it("sizes", () => {
    expect([humanSize(10), humanSize(5 * 1024 ** 2), humanSize(1.5 * 1024 ** 3)]).toEqual(["1 MB", "5 MB", "1.5 GB"]);
  });
});
