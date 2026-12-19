/**
 * Is a state-changing request from the hub's own pages? Another site's form
 * or script mustn't sign people out or change the install (T-022, T-023).
 * Uses Sec-Fetch-Site when the browser sends it, and Origin against Host.
 */
export function isForeign(request: Request): boolean {
  const site = request.headers.get("sec-fetch-site");
  const origin = request.headers.get("origin");
  const host = request.headers.get("host");
  let foreign = site !== null && site !== "same-origin" && site !== "none";
  // "null" is an opaque origin, e.g. a sandboxed plugin frame: never the hub's own page.
  if (origin === "null") return true;
  if (origin) {
    try {
      foreign ||= new URL(origin).host !== host;
    } catch {
      foreign = true;
    }
  }
  return foreign;
}
