/**
 * Forward a request to a plugin's container (D-019, T-015 PR B).
 *
 *   /m/<id>/<rest>      → <url>/<rest>       pages, the panels' frames
 *   /api/m/<id>/<rest>  → <url>/api/<rest>   the plugin's API
 *
 * The hub's own credentials never reach a plugin, a plugin can't set the
 * hub's cookies or clear its data, and every proxied response is sandboxed by
 * CSP, so plugin pages run as an opaque origin even though they share the
 * hub's address.
 */

export { SANDBOX };

export const PROXY_TIMEOUT_MS = 15_000;
export const MAX_BODY_BYTES = 10 * 1024 * 1024;

import { SANDBOX } from "./frame-message";

// Hop-by-hop headers (RFC 9110 §7.6.1) plus ones fetch sets itself.
const HOP_BY_HOP = [
  "connection", "keep-alive", "proxy-connection", "te", "trailer", "transfer-encoding", "upgrade",
  "host", "content-length",
];

/** Request headers that must never reach a plugin: the hub's credentials and forwarding claims. */
const DROP_REQUEST = new Set([
  ...HOP_BY_HOP,
  "cookie", "authorization", "proxy-authorization",
  "expect", // Node's fetch refuses it; the hub has already read the request
  "forwarded", "x-forwarded-for", "x-forwarded-host", "x-forwarded-proto", "x-forwarded-prefix", "x-real-ip",
]);

/** Response headers a plugin may not send through the hub's origin. */
const DROP_RESPONSE = new Set([
  ...HOP_BY_HOP,
  "set-cookie", "set-cookie2", "clear-site-data", "service-worker-allowed",
  "access-control-allow-origin", "access-control-allow-credentials", "access-control-allow-methods",
  "access-control-allow-headers", "access-control-expose-headers", "access-control-max-age",
  "content-encoding", // fetch decodes the body, so the encoding no longer applies
]);

export interface ProxyTarget {
  moduleId: string;
  /** Plugin base URL without a trailing slash, from hub.json. */
  base: string;
  /** "/m/<id>" or "/api/m/<id>": the part of the hub's path that names the plugin. */
  prefix: string;
  /** Added before the rest of the path on the plugin: "" for pages, "/api" for the API. */
  upstreamPrefix: string;
}

export interface ProxyOptions {
  timeoutMs?: number;
  maxBodyBytes?: number;
}

function names(headerValue: string | null): string[] {
  return (headerValue ?? "").split(",").map((s) => s.trim().toLowerCase()).filter(Boolean);
}

/** Headers to send to the plugin. */
export function requestHeaders(incoming: Headers, prefix: string): Headers {
  const out = new Headers();
  const alsoDrop = new Set(names(incoming.get("connection")));
  incoming.forEach((value, key) => {
    const k = key.toLowerCase();
    if (DROP_REQUEST.has(k) || alsoDrop.has(k)) return;
    out.set(k, value);
  });
  // The body comes back decoded by fetch; ask for it plain so nothing is lost.
  out.set("accept-encoding", "identity");
  out.set("x-forwarded-prefix", prefix);
  return out;
}

/**
 * Where a plugin's redirect should send the browser: a Location on the
 * plugin's own address (absolute or root-relative) moves under the hub's
 * prefix; anything else (another site, a relative path) is left as it is.
 */
export function rewriteLocation(location: string, target: ProxyTarget): string {
  let resolved: URL;
  const base = new URL(target.base + "/");
  try {
    resolved = new URL(location, base);
  } catch {
    return location;
  }
  const pointsAtPlugin = resolved.origin === base.origin;
  const isRelativePath = !/^[a-z][a-z0-9+.-]*:/i.test(location) && !location.startsWith("//") && !location.startsWith("/");
  if (!pointsAtPlugin || isRelativePath) return location;
  const basePath = base.pathname.replace(/\/$/, "");
  let path = resolved.pathname;
  if (basePath && (path === basePath || path.startsWith(basePath + "/"))) path = path.slice(basePath.length);
  // Undo upstreamPrefix: /api/x on the plugin is /api/m/<id>/x on the hub.
  let hubPrefix = `/m/${encodeURIComponent(target.moduleId)}`;
  if (target.upstreamPrefix && (path === target.upstreamPrefix || path.startsWith(target.upstreamPrefix + "/"))) {
    path = path.slice(target.upstreamPrefix.length);
    hubPrefix = target.prefix;
  }
  return hubPrefix + (path || "/") + resolved.search + resolved.hash;
}

/** Headers to send back to the browser. */
export function responseHeaders(upstream: Headers, target: ProxyTarget): Headers {
  const out = new Headers();
  const alsoDrop = new Set(names(upstream.get("connection")));
  upstream.forEach((value, key) => {
    const k = key.toLowerCase();
    if (DROP_RESPONSE.has(k) || alsoDrop.has(k) || k.startsWith("access-control-")) return;
    if (k === "location") out.set(k, rewriteLocation(value, target));
    else out.append(k, value);
  });
  // A plugin's own CSP stays; the sandbox is added as a second policy, and
  // browsers enforce both.
  out.append("content-security-policy", `sandbox ${SANDBOX}`);
  out.set("x-content-type-options", "nosniff");
  return out;
}

/**
 * CORS for the plugin's own frames. A sandboxed page has an opaque origin,
 * so its fetch() to its own API is cross-origin (`Origin: null`). Any
 * sandboxed frame on any site sends `Origin: null` too, so the Referer must
 * also be one of *this* plugin's pages on *this* hub. No credentials: the
 * hub's cookies don't go to plugins anyway.
 */
export function corsAllowed(request: Request, moduleId: string): boolean {
  if (request.headers.get("origin") !== "null") return false;
  const referer = request.headers.get("referer");
  if (!referer) return false;
  let ref: URL;
  try {
    ref = new URL(referer);
  } catch {
    return false;
  }
  const self = new URL(request.url);
  const host = request.headers.get("host") ?? self.host;
  return ref.host === host && ref.pathname.startsWith(`/m/${encodeURIComponent(moduleId)}/`);
}

function corsHeaders(request: Request): Record<string, string> {
  const out: Record<string, string> = { "access-control-allow-origin": "null", vary: "Origin, Referer" };
  if (request.method === "OPTIONS") {
    out["access-control-allow-methods"] = "GET, HEAD, POST, PUT, PATCH, DELETE";
    const asked = request.headers.get("access-control-request-headers");
    if (asked) out["access-control-allow-headers"] = asked;
    out["access-control-max-age"] = "600";
  }
  return out;
}

/** The path on the hub after the prefix, kept as the browser sent it (encoded), plus the query. */
export function restOfPath(requestUrl: string, prefix: string): string | null {
  const url = new URL(requestUrl);
  const path = url.pathname;
  if (path !== prefix && !path.startsWith(prefix + "/")) return null;
  return path.slice(prefix.length) + url.search;
}

/** The plugin URL for a request, or null if it would leave the plugin's address. */
export function upstreamUrl(target: ProxyTarget, rest: string): URL | null {
  const base = new URL(target.base + "/");
  let url: URL;
  try {
    url = new URL(target.base + target.upstreamPrefix + rest);
  } catch {
    return null;
  }
  return url.origin === base.origin ? url : null;
}

export type FailureKind = "unreachable" | "timeout" | "too_large" | "bad_path";

const MESSAGES: Record<FailureKind, [number, string]> = {
  unreachable: [502, "isn't responding"],
  timeout: [504, "took too long to answer"],
  too_large: [413, "can't take a request this large (10 MB at most)"],
  bad_path: [400, "can't be asked for that path"],
};

/** A plain failure, as HTML for pages a person sees (in a frame) or JSON for everything else. */
export function failure(kind: FailureKind, moduleId: string, wantsHtml: boolean, cors?: Record<string, string>): Response {
  const [status, what] = MESSAGES[kind];
  const message = `The plugin '${moduleId}' ${what}.`;
  const headers: Record<string, string> = {
    "cache-control": "no-store",
    "content-security-policy": `sandbox ${SANDBOX}`,
    "x-content-type-options": "nosniff",
    ...cors,
  };
  if (wantsHtml) {
    const safe = message.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
    return new Response(
      `<!doctype html><html lang="en"><head><meta charset="utf-8"><link rel="stylesheet" href="/api/theme.css"></head>` +
        `<body class="corner-unavailable" data-testid="plugin-unavailable"><p>${safe}</p></body></html>`,
      { status, headers: { ...headers, "content-type": "text/html; charset=utf-8" } },
    );
  }
  return Response.json({ error: kind, message }, { status, headers });
}

/** Count the request body as it streams and stop it past the limit. */
function limitBody(body: ReadableStream<Uint8Array>, max: number, onTooLarge: () => void): ReadableStream<Uint8Array> {
  let seen = 0;
  return body.pipeThrough(
    new TransformStream<Uint8Array, Uint8Array>({
      transform(chunk, controller) {
        seen += chunk.byteLength;
        if (seen > max) {
          onTooLarge();
          controller.error(new Error("request body too large"));
          return;
        }
        controller.enqueue(chunk);
      },
    }),
  );
}

export async function proxy(request: Request, target: ProxyTarget, options: ProxyOptions = {}): Promise<Response> {
  const timeoutMs = options.timeoutMs ?? PROXY_TIMEOUT_MS;
  const maxBody = options.maxBodyBytes ?? MAX_BODY_BYTES;
  const wantsHtml = target.upstreamPrefix === "" && (request.headers.get("accept") ?? "").includes("text/html");
  const cors = corsAllowed(request, target.moduleId) ? corsHeaders(request) : undefined;

  const rest = restOfPath(request.url, target.prefix);
  const url = rest === null ? null : upstreamUrl(target, rest === "" ? "/" : rest);
  if (!url) return failure("bad_path", target.moduleId, wantsHtml, cors);

  // A preflight from the plugin's own frame is answered here; the plugin never sees it.
  if (request.method === "OPTIONS" && cors && request.headers.get("access-control-request-method")) {
    return new Response(null, { status: 204, headers: cors });
  }

  const declared = Number(request.headers.get("content-length") ?? "0");
  if (declared > maxBody) return failure("too_large", target.moduleId, wantsHtml, cors);

  let tooLarge = false;
  const hasBody = request.body !== null && !["GET", "HEAD"].includes(request.method);
  const body = hasBody ? limitBody(request.body!, maxBody, () => (tooLarge = true)) : undefined;

  // The timeout covers waiting for the plugin's answer to start, not a long download.
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  let upstream: Response;
  try {
    upstream = await fetch(url, {
      method: request.method,
      headers: requestHeaders(request.headers, target.prefix),
      body,
      redirect: "manual",
      cache: "no-store",
      signal: controller.signal,
      // Node's fetch needs this to stream a request body.
      ...(body ? { duplex: "half" } : {}),
    } as RequestInit);
  } catch (err) {
    if (tooLarge) return failure("too_large", target.moduleId, wantsHtml, cors);
    if (controller.signal.aborted) return failure("timeout", target.moduleId, wantsHtml, cors);
    const cause = (err as { cause?: { message?: string } }).cause?.message ?? (err as Error).message;
    console.error(`plugin ${target.moduleId} ${request.method} ${url.pathname}: ${cause}`);
    return failure("unreachable", target.moduleId, wantsHtml, cors);
  } finally {
    clearTimeout(timer);
  }
  const headers = responseHeaders(upstream.headers, target);
  if (cors) for (const [k, v] of Object.entries(cors)) headers.set(k, v);
  const noBody = request.method === "HEAD" || [101, 204, 205, 304].includes(upstream.status);
  return new Response(noBody ? null : upstream.body, { status: upstream.status, statusText: upstream.statusText, headers });
}
