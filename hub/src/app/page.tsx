import { redirect } from "next/navigation";
import { hubState } from "../core/hub";
import { currentUser } from "../core/session";
import type { Panel, Settings } from "../core/module";
import type { HubJsonModule, ServicePanel } from "../core/config";
import { PluginFrame } from "./frame";

/** One panel failing must not take the page down; it shows a small notice instead. */
async function renderPanel(moduleId: string, panel: Panel, settings: Settings, site: { name: string }) {
  try {
    return await panel.render({ settings, site });
  } catch (err) {
    console.error(`panel ${moduleId}/${panel.id} failed:`, err);
    return <p className="notice" data-testid="panel-error">This panel couldn&apos;t load.</p>;
  }
}

// hub.json can change at any time (`corner render`), so never prerender.
export const dynamic = "force-dynamic";

export default async function Home() {
  const state = hubState();
  if (!state.ok) {
    return (
      <main>
        <h1>corner hub</h1>
        <div className="notice" data-testid="setup-needed">
          <p><strong>This hub has no setup yet.</strong> {state.reason}.</p>
          <p>On the server, run <code>corner render</code>; this page picks it up on the next reload.</p>
        </div>
      </main>
    );
  }
  const user = await currentUser();
  if (!user) redirect("/login");
  const { config, active, services, missing } = state;
  // hub.json order (dependency order), built-in and plugin panels mixed.
  type Item = { meta: HubJsonModule; panel: Panel; service?: undefined } | { meta: HubJsonModule; service: ServicePanel; panel?: undefined };
  const items: Item[] = [];
  for (const meta of config.modules) {
    const builtin = active.find((m) => m.meta.id === meta.id);
    for (const panel of builtin?.hub.panels ?? []) items.push({ meta, panel });
    const plugin = services.find((s) => s.meta.id === meta.id);
    for (const service of plugin?.panels ?? []) items.push({ meta, service });
  }
  return (
    <main>
      <header className="topbar">
        <h1>{config.site.name}</h1>
        <form method="post" action="/api/auth/logout">
          <span className="muted" data-testid="signed-in-as">{user.name}{user.isAdmin ? " (admin)" : ""}</span>{" "}
          <button type="submit">Sign out</button>
        </form>
      </header>
      {items.length === 0 && <p className="muted">No module with a hub panel is turned on.</p>}
      <section className="panels">
        {await Promise.all(
          items.map(async ({ meta, panel, service }) =>
            service ? (
              <article className="panel" key={`${meta.id}/${service.id}`} data-module={meta.id} data-mode="service">
                <h2>{service.title}</h2>
                <PluginFrame src={`/m/${encodeURIComponent(meta.id)}${service.path}`} title={service.title} />
              </article>
            ) : (
              <article className="panel" key={`${meta.id}/${panel.id}`} data-module={meta.id}>
                <h2>{panel.title}</h2>
                {await renderPanel(meta.id, panel, meta.settings, config.site)}
              </article>
            ),
          ),
        )}
      </section>
      {missing.length > 0 && (
        <p className="muted">Turned on but not in this hub version: {missing.join(", ")}. An update may add them.</p>
      )}
      <p className="muted">core {config.core}</p>
    </main>
  );
}
