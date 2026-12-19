import { notFound } from "../../../../core/dispatch";
import { hubState } from "../../../../core/hub";
import { findService, proxyPage } from "../../../../core/service";
import { userFromRequest } from "../../../../core/session";

export const dynamic = "force-dynamic";

type Context = { params: Promise<{ module: string; path?: string[] }> };

/** A plugin's pages (D-019): /m/<id>/<path> is its /<path>, sandboxed. */
async function handle(request: Request, { params }: Context): Promise<Response> {
  const { module } = await params;
  const state = hubState();
  if (!state.ok) return notFound(state.reason);
  const service = findService(state.services, module);
  if (!service) return notFound(`plugin '${module}' is not turned on`);
  // Relative links in the plugin's pages need the trailing slash: /m/<id> → /m/<id>/
  const url = new URL(request.url);
  if (url.pathname === `/m/${encodeURIComponent(module)}`) {
    return new Response(null, { status: 308, headers: { location: `${url.pathname}/${url.search}` } });
  }
  return proxyPage(request, service, userFromRequest(request));
}

export { handle as GET, handle as HEAD, handle as POST, handle as PUT, handle as PATCH, handle as DELETE, handle as OPTIONS };
