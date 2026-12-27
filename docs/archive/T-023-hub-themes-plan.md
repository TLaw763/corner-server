# Slice plan: T-023 hub layout, themes, plugin panels, admin

- **Tracker item / phase:** T-023 · Phase 1, slice 4
- **Decisions:** D-023 (Accepted 2026-12-19), D-010, D-015, D-019
- **Approved:** 2026-12-19 ("you can proceed"): one theme per install with a personal light/dark/auto switch; the editor covers colours, radius and font only.

**Goal:** brook's hub gets the top bar and dock layout, its own default look, and a theme system: Clarence's look is one theme you can pick, and an admin can add or create others. Plugin panels follow the active theme, and `/admin` gets its first page.

## Layout (the same for every theme)
- **Top bar:** site name, clock, light/dark/auto toggle, who's signed in, Sign out. An Admin link shows for Jellyfin admins only.
- **Dock + deck:** one dock button per turned-on module with a panel, in `site.toml` order; the deck shows the chosen panel. With no media modules (brook today), the dock shows the core panels and an empty state that says what to turn on.
- Written fresh for corner-server. Only the layout idea comes from Clarence.

## Themes
- **A theme is data, not code:** a small JSON file with its name, colours for light and dark, corner radii, font and an optional backdrop. The hub turns it into CSS variables; nothing else in the UI hard-codes a colour.
- **Built in:** "corner", a new default look I design (clean, light and dark); and "Clarence", the panoramic glass look with its canyon backdrop and moods, ported from my copy of media-imac (2026-12-10). It can be refreshed from Clarence later.
- **Pick one:** in `/admin` → Themes, for the whole install. Each person still has their own light/dark/auto toggle.
- **Create your own:** start from any theme, change colours, radius and font with a live preview, and save under a new name (kept in the hub database).
- **Add one:** import a theme file. Export any theme as a file. That file is the start of the theme packs for the storefront later (D-015).

## Plugin panels
- `/api/theme.css` serves the active theme, so framed plugin panels match the hub and change when the theme changes.

## Admin
- `/admin`, admins only: core version and hub image tag, each module (on / built-in / plugin / missing from this hub version), site name and hostname, and the Themes section. No Update button yet (T-027).

## Out of scope
- Jellyfin theme push (T-026), TV / console / games panels (Phase 2), storefront, setup wizard.

## Delivery (one PR per step, each with tests and docs, CI green before I ask you to merge)
1. **Layout + theme engine + "corner" theme + plugin `theme.css`.**
2. **Admin page:** version and modules.
3. **Themes in admin:** pick, create with live preview, import/export.
4. **"Clarence" theme:** backdrop and moods as a theme option.
   - Built 2026-12-19: the canyon as Clarence's six pre-rendered mood pictures (still, 1280x720 WebP), not Clarence's animated canvas engine; the mood follows the clock in Auto (Light = morning, Dark = night, as on Clarence). Glass made slightly thicker than Clarence's so text passes WCAG AA over the brightest and darkest parts of each picture.
- After step 1 and after step 4, with your OK, tag a release. I'll give you the exact commands to deploy to brook and what to check, with the expected result for each.
- Decision recorded as D-023.

