import { describe, expect, it } from "vitest";
import { modeCookie, nextMode, parseMode } from "./mode";

describe("light/dark/auto (D-023)", () => {
  it("anything unknown is auto", () => {
    for (const v of [undefined, null, "", "blue", "DARK"]) expect(parseMode(v)).toBe("auto");
    expect(parseMode("dark")).toBe("dark");
  });
  it("cycles auto → light → dark → auto", () => {
    expect([nextMode("auto"), nextMode("light"), nextMode("dark")]).toEqual(["light", "dark", "auto"]);
  });
  it("the cookie is site-wide, a year, Lax", () => {
    expect(modeCookie("dark")).toBe("corner_mode=dark; Path=/; Max-Age=31536000; SameSite=Lax");
  });
});
