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
  if (origin && origin !== "null") {
    try {
      foreign ||= new URL(origin).host !== host;
    } catch {
      foreign = true;
    }
  }
  return foreign;
}
