/**
 * Themes (D-023). A theme is data: a name, colours for light and dark, corner
 * radii and a font. The hub turns the active theme into `--corner-*` CSS
 * variables in /api/theme.css, which the hub and plugins' framed panels both
 * link, so nothing in the UI hard-codes a colour.
 *
 * Every theme is checked by parseTheme before use, so a theme file can't
 * carry anything but plain values into the CSS, imported ones included.
 */
import { BACKDROPS, backdropUrl, isBackdropId } from "./backdrops";
import clarenceTheme from "./themes/clarence.json";
import cornerTheme from "./themes/corner.json";

export const THEME_SCHEMA = 1;

/** Colour slots, the same in light and dark. */
export const COLOR_KEYS = [
  "bg",          // page background
  "surface",     // panels, top bar, dock
  "surface-2",   // things on a panel: inputs, hovered dock items
  "fg",          // text
  "muted",       // secondary text
  "border",
  "accent",      // links, the selected dock item, main buttons
  "accent-fg",   // text on accent
  "ok",
  "warn",
  "danger",
] as const;
export type ColorKey = (typeof COLOR_KEYS)[number];
export type Colors = Record<ColorKey, string>;

export const RADIUS_KEYS = ["lg", "md", "sm"] as const;
export type RadiusKey = (typeof RADIUS_KEYS)[number];

export interface Theme {
  schema: number;
  id: string;
  name: string;
  font: string;
  radius: Record<RadiusKey, string>;
  light: Colors;
  dark: Colors;
  /** A built-in backdrop's id (backdrops.ts); its moods pick the picture and light or dark colours. */
  backdrop?: string;
  /** Blur behind panels, bars and the dock (glass), e.g. 12px. */
  blur?: string;
}

// Only plain values pass: no ";", "{", "}", "url(", comments or escapes.
const HEX = /^#(?:[0-9a-f]{3}|[0-9a-f]{4}|[0-9a-f]{6}|[0-9a-f]{8})$/i;
const NUM = String.raw`\d{1,3}(?:\.\d+)?%?`;
const RGB = new RegExp(String.raw`^rgba?\(\s*${NUM}\s*,\s*${NUM}\s*,\s*${NUM}\s*(?:,\s*(?:0|1|0?\.\d+)\s*)?\)$`, "i");
const LENGTH = /^(?:0|\d{1,2}(?:\.\d{1,2})?(?:px|rem))$/;
// A font list: comma-separated names, each bare (Noto Sans) or fully quoted ("Segoe UI").
const FONT_NAME = String.raw`\s*(?:-?[A-Za-z0-9][A-Za-z0-9 -]*|"[A-Za-z0-9 -]+"|'[A-Za-z0-9 -]+')\s*`;
const FONT = new RegExp(`^${FONT_NAME}(?:,${FONT_NAME})*$`);
const ID = /^[a-z0-9][a-z0-9-]{0,39}$/;

export function isColor(value: unknown): value is string {
  return typeof value === "string" && (HEX.test(value) || RGB.test(value));
}

function obj(value: unknown): Record<string, unknown> | null {
  return typeof value === "object" && value !== null && !Array.isArray(value) ? (value as Record<string, unknown>) : null;
}

/** Check a theme from JSON. Returns the theme, or every problem found (plain sentences). */
export function parseTheme(data: unknown): { theme: Theme; problems?: undefined } | { theme?: undefined; problems: string[] } {
  const problems: string[] = [];
  const d = obj(data);
  if (!d) return { problems: ["the theme isn't a JSON object"] };
  if (d.schema !== THEME_SCHEMA) problems.push(`schema must be ${THEME_SCHEMA}`);
  if (typeof d.id !== "string" || !ID.test(d.id)) problems.push("id must be lowercase letters, digits and dashes (up to 40)");
  if (typeof d.name !== "string" || !/^[^<>{};\\\u0000-\u001f]{1,40}$/.test(d.name)) problems.push("name must be 1–40 plain characters");
  if (typeof d.font !== "string" || d.font.length > 200 || !FONT.test(d.font)) problems.push("font must be a comma-separated list of font names, each plain or in matching quotes");
  const radius = obj(d.radius);
  if (!radius) problems.push("radius must be an object with lg, md and sm");
  else for (const k of RADIUS_KEYS) {
    if (typeof radius[k] !== "string" || !LENGTH.test(radius[k] as string)) problems.push(`radius.${k} must be a length like 12px or 0.75rem`);
  }
  for (const mode of ["light", "dark"] as const) {
    const colors = obj(d[mode]);
    if (!colors) { problems.push(`${mode} must be an object of colours`); continue; }
    for (const k of COLOR_KEYS) {
      if (!isColor(colors[k])) problems.push(`${mode}.${k} must be a colour like #1d2125 or rgba(0, 0, 0, 0.5)`);
    }
  }
  if (d.backdrop !== undefined && !isBackdropId(d.backdrop)) {
    problems.push(`backdrop must be one of the hub's own: ${Object.keys(BACKDROPS).join(", ")}`);
  }
  if (d.blur !== undefined && (typeof d.blur !== "string" || !LENGTH.test(d.blur))) problems.push("blur must be a length like 12px");
  const known = new Set(["schema", "id", "name", "font", "radius", "light", "dark", "backdrop", "blur"]);
  for (const k of Object.keys(d)) if (!known.has(k)) problems.push(`unknown field "${k}"`);
  if (problems.length) return { problems };
  const pick = (c: Record<string, unknown>) => Object.fromEntries(COLOR_KEYS.map((k) => [k, c[k]])) as Colors;
  return {
    theme: {
      schema: THEME_SCHEMA,
      id: d.id as string,
      name: d.name as string,
      font: d.font as string,
      radius: Object.fromEntries(RADIUS_KEYS.map((k) => [k, radius![k]])) as Theme["radius"],
      light: pick(obj(d.light)!),
      dark: pick(obj(d.dark)!),
      ...(d.backdrop !== undefined ? { backdrop: d.backdrop as string } : {}),
      ...(d.blur !== undefined ? { blur: d.blur as string } : {}),
    },
  };
}

function builtin(data: unknown): Theme {
  const parsed = parseTheme(data);
  if (!parsed.theme) throw new Error(`built-in theme is broken: ${parsed.problems.join("; ")}`);
  return parsed.theme;
}

/** Themes compiled into the hub. "corner" is the default; "Clarence" is Clarence's look (D-023). */
export const BUILTIN_THEMES: Theme[] = [builtin(cornerTheme), builtin(clarenceTheme)];
export const DEFAULT_THEME_ID = "corner";

/** The default theme. The install's picked theme comes from theme-store.ts (T-023 step 3). */
export function defaultTheme(): Theme {
  return BUILTIN_THEMES.find((t) => t.id === DEFAULT_THEME_ID)!;
}

function vars(map: Record<string, string>, indent: string): string {
  return Object.entries(map).map(([k, v]) => `${indent}--corner-${k}: ${v};`).join("\n");
}

/**
 * The CSS variables of a theme. Light by default; dark when the system asks
 * for it, unless the person picked a mode: `<html data-mode="light|dark">`.
 * Plugin frames follow too: the frame inherits the hub's `color-scheme`,
 * which is what `prefers-color-scheme` reports inside it.
 *
 * Older names stay for plugins written before D-023: --corner-radius (= lg)
 * and --corner-radius-small (= sm).
 */
export function themeCss(theme: Theme = defaultTheme()): string {
  const shared = {
    font: theme.font,
    "radius-lg": theme.radius.lg,
    "radius-md": theme.radius.md,
    "radius-sm": theme.radius.sm,
    radius: theme.radius.lg,
    "radius-small": theme.radius.sm,
    blur: theme.blur ?? "0px",
  };
  const backdrop = theme.backdrop ? BACKDROPS[theme.backdrop] : undefined;
  // url() only ever holds the hub's own path, built from a known backdrop and mood id.
  const picture = (mood: string): Record<string, string> => (backdrop ? { backdrop: `url("${backdropUrl(backdrop, mood)}")` } : {});
  const light = { ...theme.light, ...picture(backdrop?.light ?? "") };
  const dark = { ...theme.dark, ...picture(backdrop?.dark ?? "") };
  const blocks = [
    `/* corner hub theme "${theme.id}": CSS variables for the hub and its plugins */`,
    `:root {\n  color-scheme: light dark;\n${vars(shared, "  ")}\n${vars(light, "  ")}\n}`,
    `@media (prefers-color-scheme: dark) {\n  :root {\n${vars(dark, "    ")}\n  }\n}`,
    `:root[data-mode="light"] {\n  color-scheme: light;\n${vars(light, "  ")}\n}`,
    `:root[data-mode="dark"] {\n  color-scheme: dark;\n${vars(dark, "  ")}\n}`,
  ];
  // A backdrop's mood (set on <html data-mood> by the hub) picks the picture
  // and the colours that go with it; it comes last so it wins.
  for (const mood of backdrop?.moods ?? []) {
    const colors = mood.scheme === "dark" ? theme.dark : theme.light;
    blocks.push(`:root[data-mood="${mood.id}"] {\n  color-scheme: ${mood.scheme};\n${vars({ ...colors, ...picture(mood.id) }, "  ")}\n}`);
  }
  // The proxy's "plugin isn't responding" page uses this.
  blocks.push(`.corner-unavailable { margin: 0; padding: .75rem; font-family: var(--corner-font); color: var(--corner-muted); }`, "");
  return blocks.join("\n");
}
