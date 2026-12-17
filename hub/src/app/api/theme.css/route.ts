import { themeCss } from "../../../core/theme";

/** The hub's tokens as CSS variables, for plugins' framed panels and the hub itself. */
export function GET() {
  return new Response(themeCss(), {
    headers: { "content-type": "text/css; charset=utf-8", "cache-control": "no-cache", "x-content-type-options": "nosniff" },
  });
}
