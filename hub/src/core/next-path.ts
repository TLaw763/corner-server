/**
 * Only a path on this hub, never another site (open redirect). Parsed the
 * way a browser would (it drops tabs and newlines, and reads \ as /), then
 * rebuilt from the path and query alone.
 */
export function safeNext(next: string | string[] | undefined): string {
  const value = Array.isArray(next) ? next[0] : next;
  if (!value || !value.startsWith("/")) return "/";
  try {
    const base = new URL("http://hub.invalid/");
    const url = new URL(value, base);
    if (url.origin !== base.origin) return "/";
    return url.pathname + url.search;
  } catch {
    return "/";
  }
}
