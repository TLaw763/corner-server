import { dispatch, notFound } from "../../../../../core/dispatch";
import { hubState } from "../../../../../core/hub";
import { findService, proxyApi } from "../../../../../core/service";
import { unauthorized, userFromRequest } from "../../../../../core/session";

export const dynamic = "force-dynamic";

type Context = { params: Promise<{ module: string; path: string[] }> };

/** Built-in modules answer in this process; plugins (D-019) through the proxy. */
async function handle(request: Request, { params }: Context): Promise<Response> {
  const { module, path } = await params;
  const state = hubState();
  if (!state.ok) return notFound(state.reason);
  const service = findService(state.services, module);
  const user = userFromRequest(request);
  // Plugins: the user goes along when the browser sent the cookie, but a
  // session isn't required yet (their sandboxed frames can't send it; T-031).
  if (service) return proxyApi(request, service, user);
  if (!user) return unauthorized();
  // Built-in modules declare GET…DELETE only; answer HEAD and OPTIONS as Next would.
  if (request.method === "HEAD") {
    const res = await dispatch(new Request(request.url, { headers: request.headers }), state.active, module, path);
    return new Response(null, { status: res.status, headers: res.headers });
  }
  if (request.method === "OPTIONS") {
    return new Response(null, { status: 204, headers: { allow: "GET, HEAD, POST, PUT, PATCH, DELETE, OPTIONS" } });
  }
  return dispatch(request, state.active, module, path);
}

export { handle as GET, handle as HEAD, handle as POST, handle as PUT, handle as PATCH, handle as DELETE, handle as OPTIONS };
