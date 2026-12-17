/** Messages a plugin's frame may send the hub (D-019). Kept apart from React so it's unit-tested. */
/** Sandbox flags for plugin frames; the proxy sends the same as a CSP sandbox. */
export const SANDBOX = "allow-scripts allow-forms allow-popups";

export const MIN_HEIGHT = 40;
export const MAX_HEIGHT = 2000;

/** The height asked for, if this is a resize message from `frame`; else null. */
export function isResizeFrom(event: Pick<MessageEvent, "source" | "data">, frame: unknown): number | null {
  if (!frame || event.source !== frame) return null;
  const data = event.data as { type?: unknown; height?: unknown } | null;
  if (typeof data !== "object" || data === null || data.type !== "corner:resize") return null;
  return typeof data.height === "number" && Number.isFinite(data.height) ? data.height : null;
}

export function clampHeight(height: number): number {
  return Math.round(Math.min(MAX_HEIGHT, Math.max(MIN_HEIGHT, height)));
}
