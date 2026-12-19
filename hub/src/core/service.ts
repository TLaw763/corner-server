/** Route a request to a plugin (service module) through the proxy, or say why not. */
import type { ServiceModule } from "./config";
import type { User } from "./auth";
import { proxy } from "./proxy";

export function findService(services: ServiceModule[], moduleId: string): ServiceModule | undefined {
  return services.find((s) => s.meta.id === moduleId);
}

/** /m/<id>/<rest> → the plugin's /<rest>. */
export function proxyPage(request: Request, service: ServiceModule, user: User | null = null): Promise<Response> {
  const id = service.meta.id;
  return proxy(request, { moduleId: id, base: service.url, prefix: `/m/${encodeURIComponent(id)}`, upstreamPrefix: "" }, { user });
}

/** /api/m/<id>/<rest> → the plugin's /api/<rest>. */
export function proxyApi(request: Request, service: ServiceModule, user: User | null = null): Promise<Response> {
  const id = service.meta.id;
  return proxy(request, { moduleId: id, base: service.url, prefix: `/api/m/${encodeURIComponent(id)}`, upstreamPrefix: "/api" }, { user });
}
