import fs from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { BACKDROPS, backdropUrl, isBackdropId, moodAt, moodFor } from "./backdrops";

const canyon = BACKDROPS.canyon;
const at = (h: number, m = 0) => new Date(2026, 11, 19, h, m);

describe("backdrops (T-023 step 4)", () => {
  it("canyon follows Clarence's hours", () => {
    const cases: [number, string][] = [[0, "night"], [4.99, "night"], [5, "morning"], [9.5, "morning"], [10, "noon"],
      [15, "golden"], [18, "dusk"], [20, "evening"], [21.49, "evening"], [21.5, "night"], [23.9, "night"]];
    for (const [hour, mood] of cases) expect(moodAt(canyon, hour).id, String(hour)).toBe(mood);
  });

  it("covers every minute of the day with exactly one mood", () => {
    for (const b of Object.values(BACKDROPS)) {
      for (let min = 0; min < 24 * 60; min++) {
        const hour = min / 60;
        const n = b.moods.filter((m) => (m.from <= m.to ? hour >= m.from && hour < m.to : hour >= m.from || hour < m.to)).length;
        expect(n, `${b.id} at ${hour}`).toBe(1);
      }
    }
  });

  it("Light and Dark pick their own mood; Auto follows the clock", () => {
    expect(moodFor(canyon, "light", at(23)).id).toBe("morning");
    expect(moodFor(canyon, "dark", at(12)).id).toBe("night");
    expect(moodFor(canyon, "auto", at(21, 40)).id).toBe("night");
    expect(moodFor(canyon, "auto", at(21, 20)).id).toBe("evening");
    expect(moodFor(canyon, "auto", at(21, 20)).scheme).toBe("light");
  });

  it("every mood has its picture in the hub's public folder", () => {
    for (const b of Object.values(BACKDROPS)) {
      for (const m of b.moods) {
        const file = path.join(__dirname, "../../public", backdropUrl(b, m.id));
        expect(fs.existsSync(file), file).toBe(true);
        expect(fs.readFileSync(file).subarray(8, 12).toString()).toBe("WEBP");
      }
      expect(b.moods.map((m) => m.id)).toEqual(expect.arrayContaining([b.light, b.dark]));
    }
  });

  it("only known ids are backdrops", () => {
    expect(isBackdropId("canyon")).toBe(true);
    for (const bad of ["nope", "constructor", "../x", 1, null]) expect(isBackdropId(bad)).toBe(false);
  });
});
