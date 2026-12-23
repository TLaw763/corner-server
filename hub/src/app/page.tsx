import { redirect } from "next/navigation";
import { hubState } from "../core/hub";
import { currentUser } from "../core/session";
import { buildDock, pickItem, type DeckPanel } from "../core/deck";
import { HOME_ID } from "../core/home";
import type { MediaViews, Settings } from "../core/module";
import { Dock } from "./dock";
import { PluginFrame } from "./frame";
import { jellyfinWeb, mediaViews, queuePages } from "./media";
import { kindsOn } from "../core/media";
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

export default async function Home({ searchParams }: { searchParams: Promise<{ m?: string | string[]; q?: string | string[]; req?: string | string[] }> }) {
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
  const on = config.modules.map((m) => m.id);
  const media = mediaViews({
    pages: user.isAdmin ? await queuePages(config) : null,
    user, module: current?.id ?? "", query, web: await jellyfinWeb(config),
    requests: on.includes("downloads"), kinds: kindsOn(on), animeApart: on.includes("anime"),
    outcome: (Array.isArray(params.req) ? params.req[0] : params.req) ?? "",
  });
  // Rendered before the page so that on Home a section answering null (it
  // has nothing to show) is left out, heading and all. Elsewhere a panel
  // always shows, as before.
  const rendered = current
    ? await Promise.all(
        current.panels.map(async (item) => {
          const key = `${item.meta.id}/${item.panel.id}`;
          if (item.kind === "service") {
            return (
              <article className="panel" key={key} data-module={item.meta.id} data-mode="service">
                <h2>{item.panel.title}</h2>
                <PluginFrame src={`/m/${encodeURIComponent(item.meta.id)}${item.panel.path}`} title={item.panel.title} />
              </article>
            );
          }
          const content = await renderPanel(item, item.meta.settings, config.site, media);
          if ((content === null || content === undefined) && current.id === HOME_ID) return null;
          return (
            <article className={item.panel.wide ? "panel panel-wide" : "panel"} key={key}
                     data-module={item.meta.id} data-panel={item.panel.id}>
              <h2>{item.panel.title}</h2>
              {content}
            </article>
          );
        }),
      )
    : [];
  return (
    <div className="shell">
      <TopBar siteName={config.site.name} user={user} current="home" />
      <Dock items={dock} current={current?.id} />
      <main className="deck" data-testid="deck">
        {!current && (
          <div className="empty" data-testid="dock-empty">
            <p><strong>Nothing to show yet.</strong></p>
            <p className="muted">Modules you turn on for this server (series, movies, …) show up here, each with its own place in the dock.</p>
          </div>
        )}
        {current && (() => {
          const shown = rendered.filter((x) => x !== null);
          if (!shown.length && current.id === HOME_ID) {
            return (
              <div className="empty" data-testid="home-empty">
                <p><strong>Nothing here yet.</strong></p>
                <p className="muted">What you&apos;re watching, what&apos;s next and what&apos;s new in the library show up here. To add something, search in Series or Movies.</p>
              </div>
            );
          }
          return <section className="panels" data-testid={current.id === HOME_ID ? "home" : undefined}>{shown}</section>;
        })()}
        {missing.length > 0 && (
          <p className="muted">Turned on but not in this hub version: {missing.join(", ")}. An update may add them.</p>
        )}
      </main>
      <footer className="footer muted">core {config.core}</footer>
    </div>
  );
}
