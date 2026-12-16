/** Route /api/m/<module>/<path…> to a module's handler (T-005). */
import type { ApiContext, ApiRoute, Method } from "./module";
import type { ActiveModule } from "./config";

export const METHODS: Method[] = ["GET", "POST", "PUT", "PATCH", "DELETE"];

export function notFound(message: string): Response {
  return Response.json({ error: "not_found", message }, { status: 404 });
}

/** Match route path "items/:id" against ["items", "42"]. */
export function matchPath(pattern: string, path: string[]): Record<string, string> | null {
  const parts = pattern.split("/").filter(Boolean);
  if (parts.length !== path.length) return null;
  const params: Record<string, string> = {};
  for (let i = 0; i < parts.length; i++) {
    if (parts[i].startsWith(":")) params[parts[i].slice(1)] = path[i];
    else if (parts[i] !== path[i]) return null;
  }
  return params;
}

export async function dispatch(
  request: Request,
  active: ActiveModule[],
  moduleId: string,
  path: string[],
): Promise<Response> {
  const mod = active.find((m) => m.meta.id === moduleId);
  if (!mod) return notFound(`module '${moduleId}' is not turned on`);
  const method = request.method.toUpperCase();
  const routes: ApiRoute[] = mod.hub.api ?? [];
  const allowed: string[] = [];
  for (const route of routes) {
    const params = matchPath(route.path, path);
    if (!params) continue;
    allowed.push(route.method);
    if (route.method !== method) continue;
    const context: ApiContext = { settings: mod.meta.settings, path, params };
    try {
      return await route.handler(request, context);
    } catch (err) {
      console.error(`module ${moduleId} ${method} /${path.join("/")} failed:`, err);
      return Response.json({ error: "module_error", message: `module '${moduleId}' failed` }, { status: 500 });
    }
  }
  if (allowed.length) {
    return Response.json({ error: "method_not_allowed" }, { status: 405, headers: { Allow: allowed.join(", ") } });
  }
  return notFound(`module '${moduleId}' has no ${method} /${path.join("/")}`);
}
