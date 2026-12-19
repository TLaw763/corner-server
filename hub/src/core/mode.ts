/**
 * Each person's light/dark/auto choice (D-023): a plain cookie, so the server
 * renders the right mode on the first paint. Not a secret and not tied to the
 * session; "auto" follows the device.
 */
export const MODE_COOKIE = "corner_mode";
/** Sent on window when the person switches mode, with the new mode as detail. */
export const MODE_EVENT = "corner-mode";
export const MODES = ["auto", "light", "dark"] as const;
export type Mode = (typeof MODES)[number];

export function parseMode(value: string | undefined | null): Mode {
  return (MODES as readonly string[]).includes(value ?? "") ? (value as Mode) : "auto";
}

/** The next mode when the toggle is pressed: auto → light → dark → auto. */
export function nextMode(mode: Mode): Mode {
  return MODES[(MODES.indexOf(mode) + 1) % MODES.length];
}

/** The cookie the toggle writes: a year, whole site, never sent cross-site. */
export function modeCookie(mode: Mode): string {
  return `${MODE_COOKIE}=${mode}; Path=/; Max-Age=31536000; SameSite=Lax`;
}
