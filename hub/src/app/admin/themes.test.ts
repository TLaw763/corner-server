import { describe, expect, it } from "vitest";
import { idFromName } from "./themes";

describe("theme ids from names (T-023 step 3)", () => {
  it("makes a valid id", () => {
    expect(idFromName("Sam's Blue")).toBe("sam-s-blue");
    expect(idFromName("  Café  Noir!! ")).toBe("cafe-noir");
    expect(idFromName("corner copy")).toBe("corner-copy");
    expect(idFromName("!!!")).toBe("");
  });
  it("stays within 40 characters and never ends in a dash", () => {
    const id = idFromName("a".repeat(39) + " b");
    expect(id.length).toBeLessThanOrEqual(40);
    expect(id.endsWith("-")).toBe(false);
  });
});
