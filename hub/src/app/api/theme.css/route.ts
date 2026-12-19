import { getDb } from "../../../core/db";
import { activeTheme } from "../../../core/theme-store";
import { defaultTheme, themeCss } from "../../../core/theme";

export const dynamic = "force-dynamic";

/** The install's theme as CSS variables, for plugins' framed panels and the hub itself. */
export function GET() {
  let theme;
  try {
    theme = activeTheme(getDb());
  } catch (err) {
    // The page must still have colours if the database can't be read.
    console.error(`theme.css: can't read the picked theme, serving the default: ${(err as Error).message}`);
    theme = defaultTheme();
  }
  return new Response(themeCss(theme), {
    headers: { "content-type": "text/css; charset=utf-8", "cache-control": "no-cache", "x-content-type-options": "nosniff" },
  });
}
