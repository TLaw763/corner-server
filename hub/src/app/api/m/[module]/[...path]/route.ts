import { dispatch, notFound } from "../../../../../core/dispatch";
import { hubState } from "../../../../../core/hub";

export const dynamic = "force-dynamic";

type Context = { params: Promise<{ module: string; path: string[] }> };

async function handle(request: Request, { params }: Context): Promise<Response> {
  const { module, path } = await params;
  const state = hubState();
  if (!state.ok) return notFound(state.reason);
  return dispatch(request, state.active, module, path);
}

export { handle as GET, handle as POST, handle as PUT, handle as PATCH, handle as DELETE };
