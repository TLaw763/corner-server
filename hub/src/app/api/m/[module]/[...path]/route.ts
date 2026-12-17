import { dispatch, notFound } from "../../../../../core/dispatch";
import { hubState } from "../../../../../core/hub";
import { findService, proxyApi } from "../../../../../core/service";

export const dynamic = "force-dynamic";

type Context = { params: Promise<{ module: string; path: string[] }> };

/** Built-in modules answer in this process; plugins (D-019) through the proxy. */
async function handle(request: Request, { params }: Context): Promise<Response> {
  const { module, path } = await params;
  const state = hubState();
  if (!state.ok) return notFound(state.reason);
  const service = findService(state.services, module);
  if (service) return proxyApi(request, service);
  return dispatch(request, state.active, module, path);
}

export { handle as GET, handle as HEAD, handle as POST, handle as PUT, handle as PATCH, handle as DELETE, handle as OPTIONS };
