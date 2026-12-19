import { answer, requireAdminChange } from "../../../../core/admin-api";
import { getDb } from "../../../../core/db";
import { setActiveTheme } from "../../../../core/theme-store";

export const dynamic = "force-dynamic";

/** Pick the install's theme: `{"id": "<theme id>"}`. Everyone sees it on their next page load. */
export async function PUT(request: Request): Promise<Response> {
  const checked = await requireAdminChange(request);
  if (checked instanceof Response) return checked;
  const id = (checked.body as { id?: unknown } | null)?.id;
  if (typeof id !== "string" || !setActiveTheme(getDb(), id)) return answer(404, { error: "No such theme." });
  return answer(200, { ok: true, active: id });
}
