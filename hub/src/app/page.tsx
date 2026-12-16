import { hubState } from "../core/hub";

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
  const { config, active, missing } = state;
  const panels = active.flatMap(({ meta, hub }) =>
    (hub.panels ?? []).map((panel) => ({ meta, panel })),
  );
  return (
    <main>
      <h1>{config.site.name}</h1>
      {panels.length === 0 && <p className="muted">No module with a hub panel is turned on.</p>}
      <section className="panels">
        {await Promise.all(
          panels.map(async ({ meta, panel }) => (
            <article className="panel" key={`${meta.id}/${panel.id}`} data-module={meta.id}>
              <h2>{panel.title}</h2>
              {await panel.render({ settings: meta.settings, site: config.site })}
            </article>
          )),
        )}
      </section>
      {missing.length > 0 && (
        <p className="muted">Turned on but not in this hub version: {missing.join(", ")}. An update may add them.</p>
      )}
      <p className="muted">core {config.core}</p>
    </main>
  );
}
