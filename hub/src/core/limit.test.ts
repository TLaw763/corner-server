import { describe, expect, it } from "vitest";
import { FailureLimit } from "./limit";

describe("FailureLimit", () => {
  it("lets 5 failures through, then makes that username wait 30 s", () => {
    const l = new FailureLimit();
    for (let i = 0; i < 5; i++) {
      expect(l.blocked("Sam", i)).toBe(0);
      l.fail("Sam", i);
    }
    expect(l.blocked("sam", 10)).toBe(30_000 - 6); // case doesn't matter
    expect(l.blocked("other", 10)).toBe(0);
    expect(l.blocked("Sam", 4 + 30_000)).toBe(0);
  });
  it("forgets failures older than the window, and on success", () => {
    const l = new FailureLimit();
    for (let i = 0; i < 5; i++) l.fail("Sam", 0);
    expect(l.blocked("Sam", 10 * 60 * 1000)).toBe(0);
    for (let i = 0; i < 5; i++) l.fail("Kim", 0);
    l.succeed("Kim");
    expect(l.blocked("Kim", 1)).toBe(0);
  });
  it("slows everyone down when many usernames fail", () => {
    const l = new FailureLimit({ globalMax: 3 });
    l.fail("a", 0);
    l.fail("b", 0);
    l.fail("c", 0);
    expect(l.blocked("d", 1)).toBeGreaterThan(0);
  });
  it("remembers a bounded number of usernames", () => {
    const l = new FailureLimit({ maxKeys: 2, max: 1 });
    l.fail("a", 0);
    l.fail("b", 0);
    l.fail("c", 0);
    expect(l.blocked("a", 1)).toBe(0); // the oldest was dropped
    expect(l.blocked("c", 1)).toBeGreaterThan(0);
  });
});
