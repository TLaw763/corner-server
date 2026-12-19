import { describe, expect, it } from "vitest";
import { BUILTIN_THEMES, COLOR_KEYS, defaultTheme, isColor, parseTheme, themeCss, type Colors } from "./theme";
import corner from "./themes/corner.json";

const clone = () => JSON.parse(JSON.stringify(corner));

// WCAG relative luminance and contrast ratio, for #rrggbb.
function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

describe("themes (D-023)", () => {
  it("the default is the built-in corner theme", () => {
    expect(defaultTheme().id).toBe("corner");
    expect(BUILTIN_THEMES.map((t) => t.id)).toContain("corner");
  });

  it("built-in themes pass their own check", () => {
    for (const theme of BUILTIN_THEMES) expect(parseTheme(theme).theme).toEqual(theme);
  });

  it.each(["light", "dark"] as const)("corner %s text is readable (WCAG AA 4.5:1)", (mode) => {
    const c: Colors = defaultTheme()[mode];
    for (const [fg, bg] of [["fg", "bg"], ["fg", "surface"], ["fg", "surface-2"], ["muted", "surface"], ["muted", "bg"],
                            ["accent-fg", "accent"], ["accent", "surface"]] as const) {
      expect(contrast(c[fg], c[bg]), `${fg} on ${bg}`).toBeGreaterThanOrEqual(4.5);
    }
  });

  it("accepts hex and rgb(a) colours only", () => {
    for (const ok of ["#fff", "#11223344", "rgb(1, 2, 3)", "rgba(10,20,30,0.5)", "rgba(10%, 20%, 30%, .4)"]) expect(isColor(ok)).toBe(true);
    for (const bad of ["red", "#ggg", "rgb(1,2)", "url(x)", "#fff;}", "var(--x)", "rgba(1,2,3,2)"]) expect(isColor(bad)).toBe(false);
  });

  it("refuses anything that could break out of a CSS value", () => {
    const attacks: [string, (t: ReturnType<typeof clone>) => void][] = [
      ["colour", (t) => { t.light.bg = "#fff;} body{display:none"; }],
      ["font", (t) => { t.font = "x; } * { background: url(https://evil.example/)"; }],
      ["unmatched quote in font", (t) => { t.font = 'Foo", sans-serif'; }],
      ["mixed quotes in font", (t) => { t.font = `"Foo', sans-serif`; }],
      ["empty font name", (t) => { t.font = "Inter,,sans-serif"; }],
      ["radius", (t) => { t.radius.lg = "1px}"; }],
      ["id", (t) => { t.id = "Corner Theme"; }],
      ["name", (t) => { t.name = "</style><script>"; }],
    ];
    for (const [what, spoil] of attacks) {
      const t = clone(); spoil(t);
      expect(parseTheme(t).problems, what).toBeDefined();
    }
  });

  it("lists every problem in plain words", () => {
    const t = clone(); delete t.dark.accent; t.extra = 1; t.schema = 2;
    const { problems } = parseTheme(t);
    expect(problems).toEqual(expect.arrayContaining([
      "schema must be 1", 'unknown field "extra"', expect.stringContaining("dark.accent must be a colour"),
    ]));
    expect(parseTheme(null).problems).toEqual(["the theme isn't a JSON object"]);
  });

  it("accepts ordinary font lists", () => {
    for (const font of ["system-ui", "-apple-system, sans-serif", '"Plus Jakarta Sans", Inter, sans-serif', "'Segoe UI', Roboto", "Noto Sans , serif"]) {
      const t = clone(); t.font = font;
      expect(parseTheme(t).problems, font).toBeUndefined();
    }
  });

  it("keeps only the known colour slots", () => {
    const t = clone(); t.light.bonus = "#000";
    expect(parseTheme(t).problems).toBeUndefined(); // extra colour keys are ignored, never output
    expect(Object.keys(parseTheme(t).theme!.light)).toEqual([...COLOR_KEYS]);
  });

  it("CSS: light by default, dark by system, and the person's choice wins", () => {
    const css = themeCss();
    const theme = defaultTheme();
    expect(css).toContain(`--corner-bg: ${theme.light.bg};`);
    expect(css).toMatch(/@media \(prefers-color-scheme: dark\) \{\n  :root \{\n    --corner-bg: /);
    expect(css).toContain(`:root[data-mode="light"] {\n  color-scheme: light;`);
    expect(css).toContain(`:root[data-mode="dark"] {\n  color-scheme: dark;\n  --corner-bg: ${theme.dark.bg};`);
    for (const k of COLOR_KEYS) expect(css).toContain(`--corner-${k}: `);
  });

  it("CSS keeps the variable names plugins used before D-023", () => {
    const css = themeCss();
    for (const k of ["font", "radius", "radius-small", "bg", "fg", "muted", "accent", "border"]) expect(css).toContain(`--corner-${k}: `);
  });
});
