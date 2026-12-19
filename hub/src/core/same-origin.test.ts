import { describe, expect, it } from "vitest";
import { isForeign } from "./same-origin";

const req = (headers: Record<string, string>) => new Request("http://hub.local:3080/api/x", { method: "POST", headers: { host: "hub.local:3080", ...headers } });

describe("isForeign", () => {
  it("lets the hub's own pages through", () => {
    expect(isForeign(req({ "sec-fetch-site": "same-origin", origin: "http://hub.local:3080" }))).toBe(false);
    expect(isForeign(req({ origin: "http://hub.local:3080" }))).toBe(false);
    expect(isForeign(req({}))).toBe(false);   // curl, scripts on the server
  });
  it("stops other sites, cross-site fetches and opaque origins (sandboxed frames)", () => {
    expect(isForeign(req({ origin: "http://evil.example" }))).toBe(true);
    expect(isForeign(req({ "sec-fetch-site": "cross-site" }))).toBe(true);
    expect(isForeign(req({ "sec-fetch-site": "same-site", origin: "http://hub.local:3080" }))).toBe(true);
    expect(isForeign(req({ origin: "null" }))).toBe(true);
    expect(isForeign(req({ origin: "not a url" }))).toBe(true);
  });
});
