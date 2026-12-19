import { createServer, type IncomingMessage, type Server } from "node:http";
import type { AddressInfo } from "node:net";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import {
  corsAllowed,
  proxy,
  requestHeaders,
  responseHeaders,
  restOfPath,
  rewriteLocation,
  upstreamUrl,
  type ProxyTarget,
} from "./proxy";

const page: ProxyTarget = { moduleId: "weather", base: "http://weather:8080", prefix: "/m/weather", upstreamPrefix: "" };
const api: ProxyTarget = { ...page, prefix: "/api/m/weather", upstreamPrefix: "/api" };

describe("requestHeaders", () => {
  const incoming = new Headers({
    cookie: "hub_session=secret",
    authorization: "Bearer secret",
    "proxy-authorization": "Basic x",
    connection: "keep-alive, x-private",
    "x-private": "drop me (named in Connection)",
    "x-forwarded-for": "6.6.6.6",
    expect: "100-continue",
    "accept-encoding": "gzip",
    accept: "text/html",
    "content-type": "application/json",
  });
  const out = requestHeaders(incoming, "/m/weather");
  it.each(["cookie", "authorization", "proxy-authorization", "connection", "x-private", "x-forwarded-for", "expect"])(
    "drops %s", (name) => expect(out.has(name)).toBe(false),
  );
  it("keeps ordinary headers", () => {
    expect(out.get("accept")).toBe("text/html");
    expect(out.get("content-type")).toBe("application/json");
  });
  it("asks for a plain body and says the prefix", () => {
    expect(out.get("accept-encoding")).toBe("identity");
    expect(out.get("x-forwarded-prefix")).toBe("/m/weather");
  });
});

describe("requestHeaders: the signed-in user (T-022)", () => {
  const spoofed = new Headers({ "x-corner-user": "admin-id", "x-corner-user-name": "Mallory", "x-corner-admin": "1" });
  it("drops a client's own X-Corner-* headers when nobody is signed in", () => {
    const out = requestHeaders(spoofed, "/m/weather");
    for (const name of ["x-corner-user", "x-corner-user-name", "x-corner-admin"]) expect(out.has(name)).toBe(false);
  });
  it("replaces them with the signed-in user's, names URI-encoded", () => {
    const out = requestHeaders(spoofed, "/m/weather", { id: "abc123", name: "Zoë Smith", isAdmin: false });
    expect(out.get("x-corner-user")).toBe("abc123");
    expect(decodeURIComponent(out.get("x-corner-user-name")!)).toBe("Zoë Smith");
    expect(out.get("x-corner-admin")).toBe("0");
  });
});

describe("responseHeaders", () => {
  const upstream = new Headers([
    ["set-cookie", "a=1"],
    ["clear-site-data", '"*"'],
    ["service-worker-allowed", "/"],
    ["access-control-allow-origin", "*"],
    ["access-control-allow-credentials", "true"],
    ["strict-transport-security", "max-age=31536000"],
    ["alt-svc", 'h3=":443"'],
    ["link", "</x>; rel=preload"],
    ["www-authenticate", "Basic"],
    ["x-anything", "1"],
    ["etag", '"abc"'],
    ["content-encoding", "gzip"],
    ["transfer-encoding", "chunked"],
    ["content-type", "text/html"],
    ["content-security-policy", "default-src 'self'"],
    ["location", "http://weather:8080/panel?x=1"],
  ]);
  const out = responseHeaders(upstream, page);
  it.each(["set-cookie", "clear-site-data", "service-worker-allowed", "access-control-allow-origin",
    "access-control-allow-credentials", "strict-transport-security", "alt-svc", "link", "www-authenticate",
    "x-anything", "content-encoding", "transfer-encoding"])(
    "drops %s", (name) => expect(out.has(name)).toBe(false),
  );
  it("keeps allowed ones", () => expect(out.get("etag")).toBe('"abc"'));
  it("adds the sandbox and keeps the plugin's own policy", () => {
    const csp = out.get("content-security-policy")!;
    expect(csp).toContain("default-src 'self'");
    expect(csp).toContain("sandbox allow-scripts allow-forms allow-popups");
    expect(out.get("x-content-type-options")).toBe("nosniff");
  });
  it("rewrites Location", () => expect(out.get("location")).toBe("/m/weather/panel?x=1"));
});

describe("rewriteLocation", () => {
  it.each([
    ["http://weather:8080/panel", page, "/m/weather/panel"],
    ["/panel#top", page, "/m/weather/panel#top"],
    ["http://weather:8080/", page, "/m/weather/"],
    ["/api/items/1", api, "/m/weather/api/items/1"],
    ["/elsewhere", api, "/m/weather/elsewhere"],
    ["/m/weather/panel", page, "/m/weather/panel"],
    ["/api/m/weather/items", api, "/api/m/weather/items"],
    ["/m/weatherx/panel", page, "/m/weather/m/weatherx/panel"],
    ["http://other.example/x", page, "http://other.example/x"],
    ["//other.example/x", page, "//other.example/x"],
    ["panel", page, "panel"],
    ["../up", page, "../up"],
  ])("%s", (location, target, expected) => expect(rewriteLocation(location, target)).toBe(expected));
  it("strips a base path", () => {
    expect(rewriteLocation("/sub/panel", { ...page, base: "http://weather:8080/sub" })).toBe("/m/weather/panel");
  });
});

describe("paths", () => {
  it("keeps the rest as sent, with the query", () => {
    expect(restOfPath("http://hub/m/weather/a%2Fb/?q=1", "/m/weather")).toBe("/a%2Fb/?q=1");
    expect(restOfPath("http://hub/m/weather", "/m/weather")).toBe("");
    expect(restOfPath("http://hub/m/weatherx/a", "/m/weather")).toBeNull();
  });
  it("dot segments can't climb out of the prefix", () => {
    expect(restOfPath("http://hub/m/weather/../../api/health", "/m/weather")).toBeNull();
    expect(restOfPath("http://hub/m/weather/%2e%2e/x", "/m/weather")).toBeNull();
  });
  it("never leaves the plugin's address", () => {
    expect(upstreamUrl(page, "//evil.example/x")?.origin).toBe("http://weather:8080");
    expect(upstreamUrl(page, "@evil.example/x")).toBeNull();
    expect(upstreamUrl(api, "/x")?.pathname).toBe("/api/x");
  });
});

describe("corsAllowed", () => {
  const req = (headers: Record<string, string>) =>
    new Request("http://hub.local/m/weather/api/x", { headers: { host: "hub.local", ...headers } });
  it("allows the plugin's own sandboxed frame", () => {
    expect(corsAllowed(req({ origin: "null", referer: "http://hub.local/m/weather/panel" }), "weather")).toBe(true);
  });
  it.each([
    ["no Origin null", { referer: "http://hub.local/m/weather/panel" }],
    ["no Referer", { origin: "null" }],
    ["another site", { origin: "null", referer: "http://evil.example/m/weather/panel" }],
    ["another plugin's frame", { origin: "null", referer: "http://hub.local/m/other/panel" }],
    ["the hub's own page", { origin: "null", referer: "http://hub.local/" }],
    ["a prefix lookalike", { origin: "null", referer: "http://hub.local/m/weatherx/panel" }],
  ])("refuses %s", (_name, headers) => expect(corsAllowed(req(headers), "weather")).toBe(false));
});

describe("proxy against a running server", () => {
  let server: Server;
  let base = "";
  const seen: { url?: string; headers?: IncomingMessage["headers"]; length?: number } = {};
  beforeAll(async () => {
    server = createServer((req, res) => {
      if (req.url?.startsWith("/slow")) return void setTimeout(() => res.end("late"), 500);
      let length = 0;
      req.on("data", (c: Buffer) => (length += c.length));
      req.on("end", () => {
        Object.assign(seen, { url: req.url, headers: req.headers, length });
        res.setHeader("set-cookie", "plugin=1");
        res.setHeader("content-type", "application/json");
        res.end(JSON.stringify({ length }));
      });
    });
    await new Promise<void>((r) => server.listen(0, "127.0.0.1", r));
    base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  });
  afterAll(() => new Promise<void>((r) => server.close(() => r())));
  const target = (): ProxyTarget => ({ ...api, base });

  it("forwards method, path, query and body; strips credentials both ways", async () => {
    const res = await proxy(
      new Request("http://hub/api/m/weather/items/1?x=2", {
        method: "POST", body: "hello", headers: { cookie: "hub_session=s", "content-type": "text/plain" },
      }),
      target(),
    );
    expect(res.status).toBe(200);
    expect(await res.json()).toEqual({ length: 5 });
    expect(seen.url).toBe("/api/items/1?x=2");
    expect(seen.headers?.cookie).toBeUndefined();
    expect(seen.headers?.["x-forwarded-prefix"]).toBe("/m/weather");
    expect(res.headers.has("set-cookie")).toBe(false);
  });
  it("sends a body without a length (streamed in) with a Content-Length", async () => {
    const chunks = [new Uint8Array(1000), new Uint8Array(2000)];
    const body = new ReadableStream({ start(c) { chunks.forEach((x) => c.enqueue(x)); c.close(); } });
    const res = await proxy(
      new Request("http://hub/api/m/weather/up", { method: "PUT", body, duplex: "half" } as RequestInit),
      target(),
    );
    expect(await res.json()).toEqual({ length: 3000 });
    expect(seen.headers?.["content-length"]).toBe("3000");
    expect(seen.headers?.["transfer-encoding"]).toBeUndefined();
  });
  it("refuses a body over the limit, by header or while streaming", async () => {
    const declared = await proxy(
      new Request("http://hub/api/m/weather/up", { method: "POST", body: "x".repeat(20) }), target(), { maxBodyBytes: 10 },
    );
    expect(declared.status).toBe(413);
    const body = new ReadableStream({ start(c) { c.enqueue(new Uint8Array(8)); c.enqueue(new Uint8Array(8)); c.close(); } });
    const streamed = await proxy(
      new Request("http://hub/api/m/weather/up", { method: "POST", body, duplex: "half" } as RequestInit),
      target(), { maxBodyBytes: 10 },
    );
    expect(streamed.status).toBe(413);
  });
  it("doesn't count a slow upload against the timeout", async () => {
    const body = new ReadableStream({
      async start(c) {
        c.enqueue(new Uint8Array(4));
        await new Promise((r) => setTimeout(r, 150));
        c.enqueue(new Uint8Array(4));
        c.close();
      },
    });
    const res = await proxy(
      new Request("http://hub/api/m/weather/up", { method: "POST", body, duplex: "half" } as RequestInit),
      target(), { timeoutMs: 100 },
    );
    expect(await res.json()).toEqual({ length: 8 });
  });
  it("times out with 504", async () => {
    const res = await proxy(new Request("http://hub/m/weather/slow"), { ...page, base }, { timeoutMs: 50 });
    expect(res.status).toBe(504);
    expect((await res.json()).error).toBe("timeout");
  });
  it("answers 502 when the plugin is down: HTML for a page, JSON for the API", async () => {
    const down = "http://127.0.0.1:9"; // discard port: nothing listens
    const html = await proxy(new Request("http://hub/m/weather/panel", { headers: { accept: "text/html" } }), { ...page, base: down });
    expect(html.status).toBe(502);
    expect(await html.text()).toContain('data-testid="plugin-unavailable"');
    expect(html.headers.get("content-security-policy")).toContain("sandbox");
    const json = await proxy(new Request("http://hub/api/m/weather/ping", { headers: { accept: "text/html" } }), { ...api, base: down });
    expect((await json.json()).error).toBe("unreachable");
  });
  it("answers its own frame's preflight without asking the plugin", async () => {
    seen.url = undefined;
    const res = await proxy(
      new Request("http://hub.local/m/weather/api/x", {
        method: "OPTIONS",
        headers: { host: "hub.local", origin: "null", referer: "http://hub.local/m/weather/panel",
          "access-control-request-method": "POST", "access-control-request-headers": "content-type" },
      }),
      { ...page, base },
    );
    expect(res.status).toBe(204);
    expect(res.headers.get("access-control-allow-origin")).toBe("null");
    expect(res.headers.get("access-control-allow-headers")).toBe("content-type");
    expect(seen.url).toBeUndefined();
  });
});
