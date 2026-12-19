import { describe, expect, it } from "vitest";
import { FailureLimit } from "./limit";

describe("FailureLimit", () => {
  it("lets 2 tries through, then makes that username wait 30 s after the last", () => {
    const l = new FailureLimit();
    expect(l.blocked("Sam", 0)).toBe(0);
    l.attempt("Sam", 0);
    expect(l.blocked("Sam", 1)).toBe(0);
    l.attempt("Sam", 1);
    expect(l.blocked("sam", 10)).toBe(30_000 + 1 - 10); // case doesn't matter
    expect(l.blocked("other", 10)).toBe(0); // other users aren't affected
    expect(l.blocked("Sam", 30_001)).toBe(0);
  });
  it("counts tries before the answer, so a burst can't get past", () => {
    const l = new FailureLimit();
    let through = 0;
    for (let i = 0; i < 500; i++) {
      if (l.blocked("admin", 0) === 0) {
        l.attempt("admin", 0);
        through++;
      }
    }
    expect(through).toBe(2);
  });
  it("forgets tries older than the window, on success, and when forgiven", () => {
    const l = new FailureLimit();
    l.attempt("Sam", 0);
    l.attempt("Sam", 0);
    expect(l.blocked("Sam", 10 * 60 * 1000)).toBe(0);
    l.attempt("Kim", 0);
    l.attempt("Kim", 0);
    l.succeed("Kim");
    expect(l.blocked("Kim", 1)).toBe(0);
    l.attempt("Ana", 0);
    l.attempt("Ana", 5);
    l.forgive("Ana", 5); // Jellyfin was down for that one
    expect(l.blocked("Ana", 6)).toBe(0);
  });
  it("many usernames don't lock anyone else out", () => {
    const l = new FailureLimit();
    for (let i = 0; i < 1000; i++) l.attempt(`guess${i}`, 0);
    expect(l.blocked("mum", 1)).toBe(0);
  });
  it("remembers a bounded number of usernames", () => {
    const l = new FailureLimit({ maxKeys: 2, max: 1 });
    l.attempt("a", 0);
    l.attempt("b", 0);
    l.attempt("c", 0);
    expect(l.blocked("a", 1)).toBe(0); // the oldest was dropped
    expect(l.blocked("c", 1)).toBeGreaterThan(0);
  });
});
