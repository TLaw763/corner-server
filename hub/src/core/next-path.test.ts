import { describe, expect, it } from "vitest";
import { safeNext } from "./next-path";

describe("safeNext (where to go after sign-in)", () => {
  it.each([
    ["/m/weather/panel?x=1", "/m/weather/panel?x=1"],
    ["/", "/"],
    [undefined, "/"],
    [["/a", "/b"], "/a"],
  ])("keeps a path on the hub: %s", (input, want) => expect(safeNext(input as string)).toBe(want));
  it.each(["//evil.com", "/\\evil.com", "/\t/evil.com", "/\n/evil.com", "/\r\n/evil.com", "https://evil.com", "evil.com", "javascript:alert(1)", "/%09/evil.com"])(
    "never leaves the hub: %j", (input) => {
      const out = safeNext(input);
      expect(out.startsWith("/")).toBe(true);
      expect(out.startsWith("//")).toBe(false);
      expect(new URL(out, "http://brook.local/").host).toBe("brook.local");
    },
  );
});
