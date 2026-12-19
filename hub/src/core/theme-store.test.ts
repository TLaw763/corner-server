import { DatabaseSync } from "node:sqlite";
import { beforeEach, describe, expect, it } from "vitest";
import { migrate } from "./db";
import corner from "./themes/corner.json";
import {
  MAX_CUSTOM_THEMES,
  activeTheme,
  deleteTheme,
  exportTheme,
  getTheme,
  listThemes,
  saveTheme,
  setActiveTheme,
} from "./theme-store";

let db: DatabaseSync;
beforeEach(() => {
  db = new DatabaseSync(":memory:");
  migrate(db);
});

const mine = (id = "mine", name = "Mine", accent = "#aa3355") => {
  const t = JSON.parse(JSON.stringify(corner));
  t.id = id;
  t.name = name;
  t.light.accent = accent;
  return t;
};

describe("theme store (T-023 step 3)", () => {
  it("starts with the built-in default, active", () => {
    expect(listThemes(db).map((e) => `${e.theme.id}:${e.builtin}`)).toEqual(["corner:true", "clarence:true"]);
    expect(activeTheme(db).id).toBe("corner");
  });

  it("saves a custom theme, lists it after the built-ins, and makes it active", () => {
    const saved = saveTheme(db, mine());
    expect(saved).toMatchObject({ ok: true, created: true });
    saveTheme(db, mine("another", "Another"));
    expect(listThemes(db).map((e) => e.theme.id)).toEqual(["corner", "clarence", "another", "mine"]);
    expect(setActiveTheme(db, "mine")).toBe(true);
    expect(activeTheme(db).light.accent).toBe("#aa3355");
  });

  it("refuses a broken theme with its problems", () => {
    const bad = mine();
    bad.light.accent = "red; } body { display: none";
    const out = saveTheme(db, bad);
    expect(out).toMatchObject({ ok: false, status: 400 });
    expect(out.ok ? [] : out.problems.join()).toContain("light.accent");
  });

  it("never replaces a built-in, and replaces a custom one only when asked", () => {
    expect(saveTheme(db, mine("corner"))).toMatchObject({ ok: false, status: 409 });
    saveTheme(db, mine());
    expect(saveTheme(db, mine("mine", "Mine", "#000000"))).toMatchObject({ ok: false, status: 409 });
    expect(saveTheme(db, mine("mine", "Mine 2", "#000000"), { replace: true })).toMatchObject({ ok: true, created: false });
    expect(getTheme(db, "mine")?.theme).toMatchObject({ name: "Mine 2", light: { accent: "#000000" } });
  });

  it("caps the number of custom themes", () => {
    for (let i = 0; i < MAX_CUSTOM_THEMES; i++) expect(saveTheme(db, mine(`t${i}`)).ok).toBe(true);
    expect(saveTheme(db, mine("one-more"))).toMatchObject({ ok: false, status: 409 });
    expect(saveTheme(db, mine("t0", "Edited"), { replace: true }).ok).toBe(true);   // editing still works
  });

  it("broken rows don't count toward the limit", () => {
    for (let i = 0; i < MAX_CUSTOM_THEMES; i++) saveTheme(db, mine(`t${i}`));
    db.prepare("UPDATE themes SET json = 'not json' WHERE id = 't0'").run();
    expect(saveTheme(db, mine("one-more")).ok).toBe(true);
  });

  it("can't pick a theme that doesn't exist", () => {
    expect(setActiveTheme(db, "nope")).toBe(false);
    expect(activeTheme(db).id).toBe("corner");
  });

  it("deleting the active theme goes back to the default; built-ins can't be deleted", () => {
    saveTheme(db, mine());
    setActiveTheme(db, "mine");
    expect(deleteTheme(db, "corner")).toBe("builtin");
    expect(deleteTheme(db, "mine")).toBe("deleted");
    expect(deleteTheme(db, "mine")).toBe("missing");
    expect(activeTheme(db).id).toBe("corner");
  });

  it("a hand-edited row that no longer passes the check is ignored, never served", () => {
    saveTheme(db, mine());
    setActiveTheme(db, "mine");
    db.prepare("UPDATE themes SET json = ? WHERE id = 'mine'").run(JSON.stringify({ ...mine(), font: "x; } * { color: red" }));
    expect(activeTheme(db).id).toBe("corner");
    expect(listThemes(db).map((e) => e.theme.id)).toEqual(["corner", "clarence"]);
    // Its id and its place in the limit are free again: an import replaces it.
    expect(saveTheme(db, mine())).toMatchObject({ ok: true, created: true });
    expect(getTheme(db, "mine")?.theme.name).toBe("Mine");
    db.prepare("UPDATE themes SET json = 'not json' WHERE id = 'mine'").run();
    expect(getTheme(db, "mine")).toBeNull();
    // A row whose JSON names another id isn't found under either.
    db.prepare("UPDATE themes SET json = ? WHERE id = 'mine'").run(JSON.stringify(mine("other")));
    expect(getTheme(db, "mine")).toBeNull();
  });

  it("a stored theme whose id later became built in is shadowed, not listed twice", () => {
    // As if saved by a hub without the built-in "clarence".
    db.prepare("INSERT INTO themes (id, json, created_at, updated_at) VALUES ('clarence', ?, 0, 0)").run(JSON.stringify(mine("clarence", "Old mine")));
    expect(listThemes(db).filter((e) => e.theme.id === "clarence")).toEqual([expect.objectContaining({ builtin: true })]);
    expect(getTheme(db, "clarence")?.builtin).toBe(true);
    expect(saveTheme(db, mine("other")).ok).toBe(true); // doesn't count toward the limit or break saving
  });

  it("exports a file that imports back unchanged", () => {
    saveTheme(db, mine());
    const file = exportTheme(getTheme(db, "mine")!.theme);
    deleteTheme(db, "mine");
    expect(saveTheme(db, JSON.parse(file))).toMatchObject({ ok: true });
    expect(exportTheme(getTheme(db, "mine")!.theme)).toBe(file);
  });
});
