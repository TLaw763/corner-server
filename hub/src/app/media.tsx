/**
 * Media views for the series and movies panels, the details page (T-024),
 * requests and downloads (T-025), and Home (T-035). Server components only.
 */
import { headers } from "next/headers";
import type { User } from "../core/auth";
import type { HomeList, MediaViews } from "../core/module";
import type { HubJson } from "../core/config";
import { explain, library, mediaEnv, search, type ArrKind, type MediaCard, type MediaEnv, type MediaKind } from "../core/media";
import { activity, myRequests, OUTCOMES, statusIndex, type Activity, type Download, type MediaStatus } from "../core/requests";
import { allLooking, lookingLine, NO_SOURCES, type Looking } from "../core/looking";
import { homeData, type HomeCard, type HomeData } from "../core/home";

const NOUN: Record<MediaKind, { one: string; many: string }> = {
  series: { one: "show", many: "shows" },
  movies: { one: "movie", many: "movies" },
  anime: { one: "anime", many: "anime" },
};
const FIND: Record<MediaKind, string> = { series: "Find a show", movies: "Find a movie", anime: "Find an anime" };

/**
 * Jellyfin's own page for an item, on the address the browser used for the
 * hub (brook.local, a Tailscale name, an IP) and Jellyfin's port from hub.json.
 */
export async function jellyfinWeb(config: HubJson): Promise<string | null> {
  return appWeb(config, "core", "jellyfin_port", 8096);
}

/** Sonarr's and Radarr's own queue pages, for admins: where a stuck download is sorted out (T-040). */
export async function queuePages(config: HubJson): Promise<QueuePages> {
  const [tv, movie] = await Promise.all([appWeb(config, "series", "port", 8989), appWeb(config, "movies", "port", 7878)]);
  return { tv: tv && `${tv}/activity/queue`, movie: movie && `${movie}/activity/queue` };
}
export interface QueuePages { tv: string | null; movie: string | null }

async function appWeb(config: HubJson, module: string, key: string, usual: number): Promise<string | null> {
  const port = Number(config.modules.find((m) => m.id === module)?.settings?.[key] ?? usual);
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

/** What became of a request, from the route's outcome code (?req=); fixed words only. */
export function RequestOutcome({ code }: { code: string }) {
  const outcome = Object.hasOwn(OUTCOMES, code) ? OUTCOMES[code] : null;
  if (!outcome) return null;
  return (
    <p className={outcome.ok ? "request-outcome" : "notice request-outcome"} data-testid="request-outcome" data-outcome={code} role="status">
      {outcome.text}
    </p>
  );
}

export function StatusTag({ status }: { status: MediaStatus }) {
  return (
    <span className={`tag status status-${status.kind}`} data-testid="status" data-status={status.kind}>
      {status.label}
      {status.percent !== undefined && <span className="bar" aria-hidden="true"><span style={{ width: `${status.percent}%` }} /></span>}
    </span>
  );
}

/**
 * A plain form (works without JavaScript): the hub's /api/request answers
 * with a redirect back to `back` and the outcome.
 */
export function RequestForm({ type, tmdbId, back, label = "Request", children }: {
  type: "tv" | "movie"; tmdbId: number; back: string; label?: string; children?: React.ReactNode;
}) {
  return (
    <form method="post" action="/api/request" className="request-form" data-testid="request-form">
      <input type="hidden" name="type" value={type} />
      <input type="hidden" name="id" value={tmdbId} />
      <input type="hidden" name="back" value={back} />
      {children}
      <button type="submit" data-testid="request-button">{label}</button>
    </form>
  );
}

/** Why a show has no Request button (T-058). */
const NO_REQUEST = {
  added: "Already added in Sonarr.",
  none: "Can't be requested: Seerr doesn't know this one. An admin can add it in Sonarr.",
  unasked: "Can't be requested right now: Seerr didn't answer. Try again later.",
};

function Card({ card, web, status, requests, back }: {
  card: MediaCard; web: string | null; status?: MediaStatus | null; requests?: boolean; back?: string;
}) {
  const href = card.detailUrl ?? playUrl(web, card.jellyfinId);
  const body = (
    <>
      <Poster card={card} />
      <span className="poster-title">{card.title}</span>
      <span className="muted">
        {card.year ?? ""}
        {card.inLibrary && <span className="tag" data-testid="in-library">In your library</span>}
        {!card.inLibrary && status && <StatusTag status={status} />}
      </span>
    </>
  );
  // Something new: a movie is one click; a show opens its page to pick seasons.
  const canAsk = requests && !card.inLibrary && !status && card.tmdbId !== null;
  return (
    <li className="poster" data-key={card.key}>
      {href ? <a href={href}>{body}</a> : body}
      {canAsk && card.type === "movie" && <RequestForm type="movie" tmdbId={card.tmdbId!} back={back ?? "/"} />}
      {canAsk && card.type === "tv" && card.detailUrl && (
        <a className="button request-link" href={card.detailUrl} data-testid="request-seasons">Request…</a>
      )}
      {requests && !card.inLibrary && card.noId && <span className="muted" data-testid="no-request">{NO_REQUEST[card.noId]}</span>}
    </li>
  );
}

function Problem({ err }: { err: unknown }) {
  return <p className="notice" data-testid="media-error">{explain(err)}</p>;
}

export async function LibraryGrid({ env, user, kind, web, animeApart }: { env: MediaEnv; user: User; kind: MediaKind; web: string | null; animeApart?: boolean }) {
  let cards: MediaCard[];
  try {
    cards = await library(env, user.id, kind, animeApart);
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

export async function SearchBox({ env, user, kind, module, query, web, requests, outcome }: {
  env: MediaEnv; user: User; kind: MediaKind; module: string; query: string; web: string | null; requests: boolean;
  /** ?req= after a Request from a search card. */
  outcome: string;
}) {
  const form = (
    <form method="get" action="/" className="search-form" role="search" data-testid={`search-${kind}`}>
      <input type="hidden" name="m" value={module} />
      <input type="search" name="q" defaultValue={query} maxLength={100} placeholder={FIND[kind]} aria-label={FIND[kind]} />
      <button type="submit">Search</button>
    </form>
  );
  if (!query.trim()) return form;
  let cards: MediaCard[];
  // Null: Seerr couldn't be asked (not set up, or down). Search still works,
  // without statuses or Request buttons; the details page says why.
  let statuses: Map<string, MediaStatus> | null = null;
  try {
    [cards, statuses] = await Promise.all([
      search(env, user.id, kind, query),
      requests ? statusIndex(env).catch(() => null) : Promise.resolve(null),
    ]);
  } catch (err) {
    return <>{form}<Problem err={err} /></>;
  }
  const back = `/?${new URLSearchParams({ m: module, q: query })}`;
  return (
    <>
      {form}
      {requests && <RequestOutcome code={outcome} />}
      {cards.length ? (
        <ul className="posters posters-small" data-testid="search-results">
          {cards.map((c) => (
            <Card key={c.key} card={c} web={web} requests={statuses !== null} back={back}
              status={c.tmdbId !== null ? statuses?.get(`${c.type}:${c.tmdbId}`) : null} />
          ))}
        </ul>
      ) : (
        <p className="muted" data-testid="search-empty">
          Nothing found for &ldquo;{query}&rdquo;.
          {kind === "anime" && <>{" "}Not every anime is marked as one: <a href={`/?${new URLSearchParams({ m: "series", q: query })}`}>search all shows</a>.</>}
        </p>
      )}
      {!requests && <p className="muted">Adding new {NOUN[kind].many} comes with the downloads module.</p>}
    </>
  );
}

const when = (iso: string | null) => {
  if (!iso) return "";
  const d = new Date(iso);
  return d.toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
};

/** One download on its way: title, bar and how far it is. */
function DownloadRow({ d }: { d: Download }) {
  return (
    <li className={`download download-${d.state}`} data-state={d.state}>
      <DownloadTitle d={d} />
      <span className="bar" role="progressbar" aria-valuenow={d.percent} aria-valuemin={0} aria-valuemax={100} aria-label={`${d.title}: ${d.percent}%`}>
        <span style={{ width: `${d.percent}%` }} />
      </span>
      <span className="muted download-state">{`${d.label} · ${d.percent}%${d.left ? ` · ${d.left}` : ""}`}</span>
    </li>
  );
}

function DownloadTitle({ d }: { d: Download }) {
  return (
    <span className="download-title">
      {d.tmdbId ? <a href={`/details/${d.type}/${d.tmdbId}`}>{d.title}</a> : d.title}
      {d.detail && <span className="muted">{` · ${d.detail}`}</span>}
    </span>
  );
}

/** What is stuck, or finished but not taken in: why, and for an admin where to sort it out (T-040, T-059). */
export async function StuckList({ load, pages }: { load: () => Promise<Activity>; pages: QueuePages | null }) {
  const a = await load();
  // An app that couldn't be asked is named under Downloading; don't claim all is well here.
  if (!a.stuck.length) return <p className="muted" data-testid="stuck-empty">{a.problems.length ? "Can't tell right now." : "Nothing needs a look."}</p>;
  return (
    <ul className="downloads" data-testid="stuck">
      {a.stuck.map((d) => {
        const app = d.type === "tv" ? "Sonarr" : "Radarr";
        const href = pages?.[d.type];
        return (
          <li key={d.key} className="download download-attention" data-state={d.state}>
            <DownloadTitle d={d} />
            <span className="muted download-state">{d.finished ? "Downloaded, not added to the library" : `${d.percent}% downloaded`}</span>
            <span className="download-why" data-testid="download-why">
              {`${d.reason ?? `${app} says: ${d.why}`} `}
              {href ? <a href={href} data-testid="download-fix">{`Sort it out in ${app}`}</a> : "An admin can sort it out."}
            </span>
          </li>
        );
      })}
    </ul>
  );
}

/** What Sonarr and Radarr are downloading now (T-025). */
export async function DownloadsList({ load }: { load: () => Promise<Activity> }) {
  const a = await load();
  return (
    <>
      {a.problems.map((p) => <p key={p} className="notice" data-testid="media-error">{p}</p>)}
      {a.downloading.length ? (
        <ul className="downloads" data-testid="downloads">
          {a.downloading.map((d) => <DownloadRow key={d.key} d={d} />)}
        </ul>
      ) : (
        !a.problems.length && <p className="muted" data-testid="downloads-empty">Nothing downloading right now.</p>
      )}
    </>
  );
}

/** What was asked for but not found yet (T-040). */
async function LookingList({ env, kinds }: { env: MediaEnv; kinds: ArrKind[] }) {
  const l = await allLooking(env, kinds, explain);
  return (
    <>
      {l.problems.map((p) => <p key={p} className="notice" data-testid="media-error">{p}</p>)}
      {l.noSources && <p className="notice" data-testid="no-sources">{NO_SOURCES}</p>}
      {l.items.length ? (
        <ul className="arrivals" data-testid="looking">
          {l.items.map((x) => (
            <li key={x.key}>
              {x.tmdbId ? <a href={`/details/${x.type}/${x.tmdbId}`}>{x.title}</a> : x.title}
              <span className="muted">{`${x.detail ? ` · ${x.detail}` : ""} · ${lookingLine(x)}`}</span>
            </li>
          ))}
        </ul>
      ) : (
        !l.problems.length && <p className="muted" data-testid="looking-empty">Nothing is waiting to be found.</p>
      )}
    </>
  );
}

/** A title's own page: what's still missing, and why it may stay that way (T-040). */
export function LookingNote({ item, noSources }: { item: Looking; noSources: boolean }) {
  return (
    <>
      <p className="muted" data-testid="looking-note">{`${item.detail ? `Still looking for ${item.detail}` : "Still looking"} · ${lookingLine(item)}`}</p>
      {noSources && !item.unreleased && <p className="notice" data-testid="no-sources">{NO_SOURCES}</p>}
    </>
  );
}

/** What came into the library lately (T-025). */
export async function ArrivalsList({ load }: { load: () => Promise<Activity> }) {
  const a = await load();
  if (!a.arrived.length) return a.problems.length ? null : <p className="muted" data-testid="arrivals-empty">Nothing has arrived yet.</p>;
  return (
    <ul className="arrivals" data-testid="arrivals">
      {a.arrived.map((x) => (
        <li key={x.key}>
          {x.tmdbId ? <a href={`/details/${x.type}/${x.tmdbId}`}>{x.title}</a> : x.title}
          {x.detail && <span className="muted">{` · ${x.detail}`}</span>}
          {x.date && <span className="muted">{` · ${when(x.date)}`}</span>}
        </li>
      ))}
    </ul>
  );
}

/** How many downloads Home shows before "All downloads". */
export const HOME_DOWNLOADS = 4;

/** One Home card: the poster opens the details page (or Jellyfin); Play opens Jellyfin. */
function HomeTile({ card, web }: { card: HomeCard; web: string | null }) {
  const play = playUrl(web, card.jellyfinId);
  const href = card.detailUrl ?? play;
  const body = (
    <>
      {card.poster ? (
        <img className="poster-img" src={card.poster} alt="" loading="lazy" decoding="async" />
      ) : (
        <span className="poster-img poster-none" aria-hidden="true">{card.title.charAt(0).toUpperCase()}</span>
      )}
      {card.percent !== null && (
        <span className="bar home-progress" role="progressbar" aria-valuenow={card.percent} aria-valuemin={0} aria-valuemax={100}
              aria-label={`${card.title}: ${card.percent}% watched`}>
          <span style={{ width: `${card.percent}%` }} />
        </span>
      )}
      <span className="poster-title">{card.title}</span>
      {card.subtitle && <span className="muted home-sub">{card.subtitle}</span>}
    </>
  );
  return (
    <li className="poster home-card" data-key={card.key} data-kind={card.kind}>
      {href ? <a href={href}>{body}</a> : body}
      {play && card.kind !== "series" && (card.percent !== null || card.kind === "episode") && (
        <a className="button home-play" href={play} data-testid="home-play">{card.percent !== null ? "Resume" : "Play"}</a>
      )}
    </li>
  );
}

const HOME_TEST_ID: Record<HomeList, string> = { resume: "home-resume", nextUp: "home-next-up", latest: "home-latest" };

/** A Home row, or null when the list is empty (Home leaves the section out). */
export async function homeRow(load: () => Promise<HomeData>, list: HomeList, web: string | null): Promise<React.ReactNode | null> {
  let data: HomeData;
  try {
    data = await load();
  } catch (err) {
    // Jellyfin down or no key: said once, in the first section, not three times.
    return list === "resume" ? <Problem err={err} /> : null;
  }
  const cards = data[list];
  if (!cards.length) return null;
  return (
    <ul className="home-row" data-testid={HOME_TEST_ID[list]}>
      {cards.map((c) => <HomeTile key={c.key} card={c} web={web} />)}
    </ul>
  );
}

/** Home: the first few downloads and a link to the Downloads view; null when nothing downloads and nothing is wrong. Stuck ones are only counted (T-059). */
export async function downloadsNow(load: () => Promise<Activity>): Promise<React.ReactNode | null> {
  const a = await load();
  const problems = a.problems.map((p) => <p key={p} className="notice" data-testid="media-error">{p}</p>);
  const stuck = a.stuck.length ? `${a.stuck.length} need${a.stuck.length === 1 ? "s" : ""} a look` : null;
  if (!a.downloading.length) {
    if (!stuck) return problems.length ? <>{problems}</> : null;
    return (
      <>
        {problems}
        <p className="muted" data-testid="home-stuck">{a.problems.length ? "" : "Nothing right now, but "}<a href="/?m=downloads">{stuck}</a>.</p>
      </>
    );
  }
  const shown = a.downloading.slice(0, HOME_DOWNLOADS);
  return (
    <>
      {problems}
      <ul className="downloads" data-testid="home-downloads">
        {shown.map((d) => <DownloadRow key={d.key} d={d} />)}
      </ul>
      <p className="home-more">
        <a href="/?m=downloads" data-testid="home-all-downloads">
          {a.downloading.length > shown.length ? `All downloads (${a.downloading.length})` : "All downloads"}
        </a>
        {stuck && <span className="muted" data-testid="home-stuck">{` · ${stuck}`}</span>}
      </p>
    </>
  );
}

/** Home: the person's own latest requests; null when they have none. */
export async function yourRequests(env: MediaEnv, user: User): Promise<React.ReactNode | null> {
  let list;
  try {
    list = await myRequests(env, user);
  } catch (err) {
    return <Problem err={err} />;
  }
  if (!list.length) return null;
  return (
    <ul className="arrivals home-requests" data-testid="home-requests">
      {list.map((r) => (
        <li key={r.key} data-status={r.status.kind}>
          <a href={`/details/${r.type}/${r.tmdbId}`}>{r.title}</a>
          {r.seasons && <span className="muted">{` · ${r.seasons}`}</span>}
          {" "}<StatusTag status={r.status} />
        </li>
      ))}
    </ul>
  );
}

/** The views a module's panels get, for this person and this page. */
export function mediaViews({ pages = null, user, module, query, web, requests, kinds, animeApart = false, outcome = "", env = mediaEnv() }: {
  /** Sonarr's and Radarr's queue pages; null for anyone but an admin. */
  pages?: QueuePages | null;
  user: User; module: string; query: string; web: string | null;
  /** ?req= after a Request from a search card (T-025). */
  outcome?: string;
  /** The downloads module is on: requests through Seerr (T-025). */
  requests: boolean;
  /** The media kinds that are on (series, movies). */
  kinds: ArrKind[];
  /** The anime module is on: Shows leaves its folder out (T-026). */
  animeApart?: boolean;
  env?: MediaEnv;
}): MediaViews {
  // One look at the queues and history per page, however many panels show them.
  let pending: Promise<Activity> | null = null;
  const load = () => (pending ??= activity(env, kinds, explain));
  // Home's three Jellyfin lists come from one fetch, however many sections show them.
  let home: Promise<HomeData> | null = null;
  const loadHome = () => (home ??= homeData(env, user.id, kinds));
  return {
    library: async (kind) => <LibraryGrid env={env} user={user} kind={kind} web={web} animeApart={animeApart} />,
    search: async (kind) => <SearchBox env={env} user={user} kind={kind} module={module} query={query} web={web} requests={requests} outcome={outcome} />,
    downloads: async () => <DownloadsList load={load} />,
    stuck: async () => <StuckList load={load} pages={pages} />,
    looking: async () => <LookingList env={env} kinds={kinds} />,
    arrivals: async () => <ArrivalsList load={load} />,
    home: (list) => homeRow(loadHome, list, web),
    downloadsNow: () => downloadsNow(load),
    yourRequests: async () => (requests ? yourRequests(env, user) : null),
  };
}
