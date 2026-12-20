import { redirect } from "next/navigation";
import { hubState } from "../core/hub";
import { currentUser } from "../core/session";
import { buildDock, pickItem, type DeckPanel } from "../core/deck";
import type { MediaViews, Settings } from "../core/module";
import { PluginFrame } from "./frame";
import { jellyfinWeb, mediaViews } from "./media";
import { TopBar } from "./topbar";

/** One panel failing must not take the page down; it shows a small notice instead. */
async function renderPanel(item: DeckPanel & { kind: "builtin" }, settings: Settings, site: { name: string }, media: MediaViews) {
  try {
    return await item.panel.render({ settings, site, media });
  } catch (err) {
    console.error(`panel ${item.meta.id}/${item.panel.id} failed:`, err);
    return <p className="notice" data-testid="panel-error">This panel couldn&apos;t load.</p>;
  }
}

// hub.json can change at any time (`corner render`), so never prerender.
export const dynamic = "force-dynamic";

export default async function Home({ searchParams }: { searchParams: Promise<{ m?: string | string[]; q?: string | string[] }> }) {
  const user = await currentUser();
  if (!user) redirect("/login");
  const state = hubState();
  if (!state.ok) {
    return (
      <div className="shell">
        <TopBar siteName="corner hub" user={user} current="home" />
        <main className="deck">
          <div className="notice" data-testid="setup-needed">
            <p><strong>This hub has no setup yet.</strong> {state.reason}.</p>
            <p>On the server, run <code>corner render</code>; this page picks it up on the next reload.</p>
          </div>
        </main>
      </div>
    );
  }
  const { config, active, services, missing } = state;
  const dock = buildDock(config, active, services);
  const params = await searchParams;
  const current = pickItem(dock, params.m);
  const query = (Array.isArray(params.q) ? params.q[0] : params.q) ?? "";
  // Lazy: nothing calls Jellyfin or the *arrs unless a panel asks.
  const media = mediaViews({ user, module: current?.id ?? "", query, web: await jellyfinWeb(config) });
  return (
    <div className="shell">
      <TopBar siteName={config.site.name} user={user} current="home" />
      {dock.length > 0 && (
        <nav className="dock" aria-label="Modules" data-testid="dock">
          {dock.map((item) => (
            <a key={item.id} href={`/?m=${encodeURIComponent(item.id)}`} className="dock-item"
               aria-current={item.id === current?.id ? "page" : undefined} data-dock={item.id}>
              <span className="dock-mark" aria-hidden="true">{item.name.charAt(0).toUpperCase()}</span>
              <span>{item.name}</span>
            </a>
          ))}
        </nav>
      )}
      <main className="deck" data-testid="deck">
        {!current && (
          <div className="empty" data-testid="dock-empty">
            <p><strong>Nothing to show yet.</strong></p>
            <p className="muted">Modules you turn on for this server (series, movies, …) show up here, each with its own place in the dock.</p>
          </div>
        )}
        {current && (
          <section className="panels">
            {await Promise.all(
              current.panels.map(async (item) =>
                item.kind === "service" ? (
                  <article className="panel" key={`${item.meta.id}/${item.panel.id}`} data-module={item.meta.id} data-mode="service">
                    <h2>{item.panel.title}</h2>
                    <PluginFrame src={`/m/${encodeURIComponent(item.meta.id)}${item.panel.path}`} title={item.panel.title} />
                  </article>
                ) : (
                  <article className={item.panel.wide ? "panel panel-wide" : "panel"} key={`${item.meta.id}/${item.panel.id}`}
                           data-module={item.meta.id} data-panel={item.panel.id}>
                    <h2>{item.panel.title}</h2>
                    {await renderPanel(item, item.meta.settings, config.site, media)}
                  </article>
                ),
              ),
            )}
          </section>
        )}
        {missing.length > 0 && (
          <p className="muted">Turned on but not in this hub version: {missing.join(", ")}. An update may add them.</p>
        )}
      </main>
      <footer className="footer muted">core {config.core}</footer>
    </div>
  );
}
