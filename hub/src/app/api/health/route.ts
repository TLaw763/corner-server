import { hubState } from "../../../core/hub";

export const dynamic = "force-dynamic";

export function GET() {
  const state = hubState();
  if (!state.ok) {
    return Response.json({ ok: false, reason: state.reason }, { status: 503 });
  }
  return Response.json({
    ok: true,
    core: state.config.core,
    site: state.config.site.name,
    modules: state.active.map((m) => m.meta.id),
    missing: state.missing,
  });
}
