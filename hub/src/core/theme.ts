/**
 * The hub's design tokens as CSS variables (T-015 PR B). Plugins link
 * /api/theme.css so their framed panels match the hub; the hub uses the same
 * file. Placeholder values until the real theme lands (Phase 1).
 */
export const TOKENS = {
  light: { bg: "#ffffff", fg: "#1d1d1f", muted: "#6e6e73", accent: "#0a66c2", border: "#d2d2d7" },
  dark: { bg: "#1c1c1e", fg: "#f5f5f7", muted: "#a1a1a6", accent: "#4da3ff", border: "#3a3a3c" },
} as const;

export const SHARED = { font: "system-ui, sans-serif", radius: "14px", "radius-small": "6px" } as const;

function vars(map: Record<string, string>): string {
  return Object.entries(map).map(([k, v]) => `  --corner-${k}: ${v};`).join("\n");
}

export function themeCss(): string {
  return [
    "/* corner hub theme: CSS variables for the hub and its plugins */",
    `:root {\n  color-scheme: light dark;\n${vars(SHARED)}\n${vars(TOKENS.light)}\n}`,
    `@media (prefers-color-scheme: dark) {\n  :root {\n${vars(TOKENS.dark).replace(/^/gm, "  ")}\n  }\n}`,
    // The proxy's "plugin isn't responding" page uses this.
    `.corner-unavailable { margin: 0; padding: .75rem; font-family: var(--corner-font); color: var(--corner-muted); }`,
    "",
  ].join("\n");
}
