import { describe, expect, it } from "vitest";
import type { ActiveModule } from "./config";
import { dispatch, matchPath } from "./dispatch";

const active: ActiveModule[] = [
  {
    meta: { id: "tv", name: "TV", version: "1.0.0", kind: "module", provides: [], settings: { host: "tv.local" }, hub: {} },
    hub: {
      id: "tv",
      api: [
        { method: "GET", path: "status", handler: (_r, { settings }) => Response.json({ host: settings.host }) },
        { method: "POST", path: "input/:n", handler: (_r, { params }) => Response.json({ n: params.n }) },
        { method: "GET", path: "boom", handler: () => { throw new Error("boom"); } },
      ],
    },
  },
];
const req = (method = "GET") => new Request("http://hub/api/m/x", { method });

describe("matchPath", () => {
  it("matches literal and :param segments", () => {
    expect(matchPath("input/:n", ["input", "2"])).toEqual({ n: "2" });
    expect(matchPath("status", ["status"])).toEqual({});
    expect(matchPath("status", ["status", "x"])).toBeNull();
    expect(matchPath("a/b", ["a", "c"])).toBeNull();
  });
});

describe("dispatch", () => {
  it("calls the handler with the module's settings", async () => {
    const res = await dispatch(req(), active, "tv", ["status"]);
    expect(res.status).toBe(200);
    expect(await res.json()).toEqual({ host: "tv.local" });
  });
  it("passes route params", async () => {
    const res = await dispatch(req("POST"), active, "tv", ["input", "3"]);
    expect(await res.json()).toEqual({ n: "3" });
  });
  it("404s a module that is off or unknown", async () => {
    expect((await dispatch(req(), active, "games", ["x"])).status).toBe(404);
  });
  it("404s an unknown path", async () => {
    expect((await dispatch(req(), active, "tv", ["nope"])).status).toBe(404);
  });
  it("405s a known path with the wrong method, with Allow", async () => {
    const res = await dispatch(req("DELETE"), active, "tv", ["status"]);
    expect(res.status).toBe(405);
    expect(res.headers.get("Allow")).toBe("GET");
  });
  it("turns a handler crash into a 500 without leaking the error", async () => {
    const original = console.error;
    console.error = () => {};
    try {
      const res = await dispatch(req(), active, "tv", ["boom"]);
      expect(res.status).toBe(500);
      expect(JSON.stringify(await res.json())).not.toContain("boom");
    } finally {
      console.error = original;
    }
  });
});
