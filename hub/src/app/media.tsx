/** Media views for the series and movies panels and the details page (T-024). Server components only. */
import { headers } from "next/headers";
import type { User } from "../core/auth";
import type { MediaViews } from "../core/module";
import type { HubJson } from "../core/config";
import { explain, library, mediaEnv, search, type MediaCard, type MediaEnv, type MediaKind } from "../core/media";

const NOUN: Record<MediaKind, { one: string; many: string }> = {
  series: { one: "show", many: "shows" },
  movies: { one: "movie", many: "movies" },
};

/**
 * Jellyfin's own page for an item, on the address the browser used for the
 * hub (brook.local, a Tailscale name, an IP) and Jellyfin's port from hub.json.
 */
export async function jellyfinWeb(config: HubJson): Promise<string | null> {
  const core = config.modules.find((m) => m.id === "core");
  const port = Number(core?.settings?.jellyfin_port ?? 8096);
  const host = (await headers()).get("host") ?? "";
  const name = host.replace(/:\d+$/, "");
  if (!Number.isInteger(port) || port < 1 || port > 65535) return null;
  if (!/^[A-Za-z0-9.-]{1,253}$/.test(name) && !/^\[[0-9A-Fa-f:.]+\]$/.test(name)) return null;
  return `http://${name}:${port}`;
}

export function playUrl(web: string | null, jellyfinId: string | null): string | null {
  return web && jellyfinId ? `${web}/web/#/details?id=${encodeURIComponent(jellyfinId)}` : null;
}

function Poster({ card }: { card: MediaCard }) {
  return card.poster ? (
    // Posters come through the hub (Jellyfin) or from TMDB/TheTVDB; sizes vary, so no next/image.
    <img className="poster-img" src={card.poster} alt="" loading="lazy" decoding="async" referrerPolicy="no-referrer" />
  ) : (
    <span className="poster-img poster-none" aria-hidden="true">{card.title.charAt(0).toUpperCase()}</span>
  );
}

function Card({ card, web }: { card: MediaCard; web: string | null }) {
  const href = card.detailUrl ?? playUrl(web, card.jellyfinId);
  const body = (
    <>
      <Poster card={card} />
      <span className="poster-title">{card.title}</span>
      <span className="muted">
        {card.year ?? ""}
        {card.inLibrary && <span className="tag" data-testid="in-library">In your library</span>}
      </span>
    </>
  );
  return (
    <li className="poster" data-key={card.key}>
      {href ? <a href={href}>{body}</a> : body}
    </li>
  );
}

function Problem({ err }: { err: unknown }) {
  return <p className="notice" data-testid="media-error">{explain(err)}</p>;
}

export async function LibraryGrid({ env, user, kind, web }: { env: MediaEnv; user: User; kind: MediaKind; web: string | null }) {
  let cards: MediaCard[];
  try {
    cards = await library(env, user.id, kind);
  } catch (err) {
    return <Problem err={err} />;
  }
  if (!cards.length) {
    return (
      <p className="muted" data-testid="library-empty">
        No {NOUN[kind].many} yet. They show up here once they&apos;re in the media folder and Jellyfin has scanned them.
      </p>
    );
  }
  return (
    <>
      <p className="muted" data-testid="library-count">{cards.length} {cards.length === 1 ? NOUN[kind].one : NOUN[kind].many}</p>
      <ul className="posters" data-testid={`library-${kind}`}>
        {cards.map((c) => <Card key={c.key} card={c} web={web} />)}
      </ul>
    </>
  );
}

export async function SearchBox({ env, user, kind, module, query, web }: {
  env: MediaEnv; user: User; kind: MediaKind; module: string; query: string; web: string | null;
}) {
  const form = (
    <form method="get" action="/" className="search-form" role="search" data-testid={`search-${kind}`}>
      <input type="hidden" name="m" value={module} />
      <input type="search" name="q" defaultValue={query} maxLength={100} placeholder={`Find a ${NOUN[kind].one}`} aria-label={`Find a ${NOUN[kind].one}`} />
      <button type="submit">Search</button>
    </form>
  );
  if (!query.trim()) return form;
  let cards: MediaCard[];
  try {
    cards = await search(env, user.id, kind, query);
  } catch (err) {
    return <>{form}<Problem err={err} /></>;
  }
  return (
    <>
      {form}
      {cards.length ? (
        <ul className="posters posters-small" data-testid="search-results">
          {cards.map((c) => <Card key={c.key} card={c} web={web} />)}
        </ul>
      ) : (
        <p className="muted" data-testid="search-empty">Nothing found for &ldquo;{query}&rdquo;.</p>
      )}
      <p className="muted">Adding new {NOUN[kind].many} comes with the downloads module.</p>
    </>
  );
}

/** The views a module's panels get, for this person and this page. */
export function mediaViews({ user, module, query, web, env = mediaEnv() }: {
  user: User; module: string; query: string; web: string | null; env?: MediaEnv;
}): MediaViews {
  return {
    library: async (kind) => <LibraryGrid env={env} user={user} kind={kind} web={web} />,
    search: async (kind) => <SearchBox env={env} user={user} kind={kind} module={module} query={query} web={web} />,
  };
}
