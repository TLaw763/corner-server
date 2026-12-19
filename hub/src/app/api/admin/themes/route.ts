import { answer, requireAdmin, requireAdminChange } from "../../../../core/admin-api";
import { getDb } from "../../../../core/db";
import { activeThemeId, listThemes, saveTheme } from "../../../../core/theme-store";

export const dynamic = "force-dynamic";

/** Every theme of this install and which one is active (T-023 step 3). */
export function GET(request: Request): Response {
  const user = requireAdmin(request);
  if (user instanceof Response) return user;
  const db = getDb();
  return answer(200, {
    active: activeThemeId(db),
    themes: listThemes(db).map((e) => ({ builtin: e.builtin, theme: e.theme })),
  });
}

/** Add a theme: made in the editor, or an imported file. Never replaces one (409). */
export async function POST(request: Request): Promise<Response> {
  const checked = await requireAdminChange(request);
  if (checked instanceof Response) return checked;
  const result = saveTheme(getDb(), checked.body);
  if (!result.ok) return answer(result.status, { error: result.problems.join("; "), problems: result.problems });
  return answer(201, { ok: true, theme: result.theme });
}
