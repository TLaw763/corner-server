import { answer, requireAdmin, requireAdminChange, requireAdminDelete } from "../../../../../core/admin-api";
import { getDb } from "../../../../../core/db";
import { deleteTheme, exportTheme, getTheme, saveTheme } from "../../../../../core/theme-store";

export const dynamic = "force-dynamic";

type Ctx = { params: Promise<{ id: string }> };

/** Export a theme as a file (any theme, built-in ones too). */
export async function GET(request: Request, { params }: Ctx): Promise<Response> {
  const user = requireAdmin(request);
  if (user instanceof Response) return user;
  const entry = getTheme(getDb(), (await params).id);
  if (!entry) return answer(404, { error: "No such theme." });
  // The id passed the theme check (lowercase letters, digits, dashes), so it is safe in the file name.
  return new Response(exportTheme(entry.theme), {
    headers: {
      "content-type": "application/json; charset=utf-8",
      "content-disposition": `attachment; filename="corner-theme-${entry.theme.id}.json"`,
      "x-content-type-options": "nosniff",
      "cache-control": "no-store",
    },
  });
}

/** Save changes to a custom theme. The id in the body must be this one. */
export async function PUT(request: Request, { params }: Ctx): Promise<Response> {
  const checked = await requireAdminChange(request);
  if (checked instanceof Response) return checked;
  const id = (await params).id;
  const db = getDb();
  const entry = getTheme(db, id);
  if (!entry) return answer(404, { error: "No such theme." });
  if (entry.builtin) return answer(409, { error: "Built-in themes can't be changed; save a copy under a new name." });
  const body = checked.body as { id?: unknown } | null;
  if (typeof body !== "object" || body === null || body.id !== id) return answer(400, { error: `The theme's id must stay "${id}".` });
  const result = saveTheme(db, body, { replace: true });
  if (!result.ok) return answer(result.status, { error: result.problems.join("; "), problems: result.problems });
  return answer(200, { ok: true, theme: result.theme });
}

/** Delete a custom theme; if it was active, the install goes back to the default. */
export async function DELETE(request: Request, { params }: Ctx): Promise<Response> {
  const user = requireAdminDelete(request);
  if (user instanceof Response) return user;
  const out = deleteTheme(getDb(), (await params).id);
  if (out === "builtin") return answer(409, { error: "Built-in themes can't be deleted." });
  if (out === "missing") return answer(404, { error: "No such theme." });
  return answer(200, { ok: true });
}
