/**
 * /details/<tv|movie>/<tmdbId> (T-024, Clarence's path, D-010): poster,
 * overview, seasons or runtime, and where to play it in Jellyfin. With the
 * downloads module (T-025, D-025): what's become of it, and a Request form
 * (a show's seasons as checkboxes; a plain form, no JavaScript needed).
 */
import { notFound, redirect } from "next/navigation";
import { buildDock } from "../../../../core/deck";
import { hubState } from "../../../../core/hub";
import { details, explain, KIND_OF, kindsOn, mediaEnv, type MediaDetails, type MediaType } from "../../../../core/media";
import { currentUser } from "../../../../core/session";
import { Dock } from "../../../dock";
import { TopBar } from "../../../topbar";
import { jellyfinWeb, playUrl, RequestForm, StatusTag } from "../../../media";
import { requestInfo, type RequestInfo, type SeasonChoice } from "../../../../core/requests";

export const dynamic = "force-dynamic";

function facts(d: MediaDetails): string[] {
  const out: string[] = [];
  if (d.year) out.push(String(d.year));
  if (d.seasons) out.push(`${d.seasons} season${d.seasons === 1 ? "" : "s"}`);
  if (d.runtime) out.push(d.type === "tv" ? `about ${d.runtime} min an episode` : `${Math.floor(d.runtime / 60) ? `${Math.floor(d.runtime / 60)} h ` : ""}${d.runtime % 60} min`);
  if (d.by) out.push(d.by);
  return out;
}

const OUTCOME: Record<string, string> = {
  requested: "Requested: it's on its way.",
  waiting: "Requested. It waits for an admin to approve it.",
};

/** Seasons asked for show their state; the rest are ticked checkboxes (inside the request form). */
function SeasonList({ seasons }: { seasons: SeasonChoice[] }) {
  return (
    <ul className="season-list">
      {seasons.map((s) => (
        <li key={s.number} data-season={s.number}>
          {s.status ? (
            <span className="season-done">{`${s.name} `}<StatusTag status={s.status} /></span>
          ) : (
            <label>
              <input type="checkbox" name="season" value={s.number} defaultChecked />
              {s.name}{s.episodes ? <span className="muted">{` · ${s.episodes} episodes`}</span> : null}
            </label>
          )}
        </li>
      ))}
    </ul>
  );
}

function one(v: string | string[] | undefined): string {
  return (Array.isArray(v) ? v[0] : v) ?? "";
}

export default async function Details({ params, searchParams }: {
  params: Promise<{ type: string; id: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { type, id } = await params;
  const query = await searchParams;
  const user = await currentUser();
  if (!user) redirect(`/login?next=${encodeURIComponent(`/details/${type}/${id}`)}`);
  const state = hubState();
  if (!state.ok || (type !== "tv" && type !== "movie") || !/^\d{1,9}$/.test(id)) notFound();
  const kind = KIND_OF[type as MediaType];
  if (!kindsOn(state.config.modules.map((m) => m.id)).includes(kind)) notFound();

  let item: MediaDetails | null = null;
  let problem: string | null = null;
  try {
    item = await details(mediaEnv(), user.id, type as MediaType, Number(id));
  } catch (err) {
    problem = explain(err);
  }
  if (!item && !problem) notFound();
  const play = item ? playUrl(await jellyfinWeb(state.config), item.jellyfinId) : null;

  // Requests (T-025): only with the downloads module; Seerr failing never breaks the page.
  const requests = state.config.modules.some((m) => m.id === "downloads");
  let info: RequestInfo | null = null;
  let requestProblem: string | null = null;
  if (item && requests) {
    try {
      info = await requestInfo(mediaEnv(), type as MediaType, Number(id));
    } catch (err) {
      requestProblem = explain(err);
    }
  }
  const outcome = one(query.req);
  const said = OUTCOME[outcome] ?? (outcome === "refused" || outcome === "error" ? one(query.why).slice(0, 300) || "That didn't work." : null);
  const open = info?.seasons.filter((s) => !s.status) ?? [];
  const here = `/details/${type}/${id}`;

  return (
    <div className="shell">
      <TopBar siteName={state.config.site.name} user={user} />
      <Dock items={buildDock(state.config, state.active, state.services)} current={kind} />
      <main className="deck">
        <p className="back"><a href={`/?m=${kind}`}>&larr; Back to {state.config.modules.find((m) => m.id === kind)?.name || kind}</a></p>
        {problem && <p className="notice" data-testid="media-error">{problem}</p>}
        {item && (
          <article className="panel details" data-testid="details" data-key={item.key}>
            {item.poster ? (
              // A plain img: the poster is the hub's proxy or TMDB/TheTVDB, sizes vary.
              <img className="details-poster" src={item.poster} alt="" referrerPolicy="no-referrer" />
            ) : (
              <span className="details-poster poster-none" aria-hidden="true">{item.title.charAt(0).toUpperCase()}</span>
            )}
            <div className="details-body">
              <h2>{item.title}</h2>
              <p className="muted" data-testid="details-facts">{facts(item).join(" · ")}</p>
              {item.genres.length > 0 && <p className="row">{item.genres.map((g) => <span key={g} className="tag">{g}</span>)}</p>}
              {item.overview && <p data-testid="details-overview">{item.overview}</p>}
              {said && (
                <p className={outcome === "refused" || outcome === "error" ? "notice" : "tag status-requested"} data-testid="request-outcome" data-outcome={outcome} role="status">
                  {outcome === "refused" ? `Seerr said: ${said}` : said}
                </p>
              )}
              {item.inLibrary ? (
                <p className="row">
                  <span className="tag" data-testid="in-library">In your library</span>
                  {play && <a className="button" href={play} data-testid="play-in-jellyfin">Play in Jellyfin</a>}
                </p>
              ) : !requests ? (
                <p className="muted" data-testid="not-in-library">Not in your library. Adding it comes with the downloads module.</p>
              ) : info?.status ? (
                <p className="row"><StatusTag status={info.status} /></p>
              ) : null}
              {requestProblem && <p className="muted" data-testid="request-problem">{requestProblem}</p>}
              {info && item.type === "movie" && !item.inLibrary && !info.status && (
                <RequestForm type="movie" tmdbId={item.tmdbId!} back={here} />
              )}
              {info && item.type === "tv" && info.seasons.length > 0 && (
                <section className="seasons" data-testid="seasons">
                  <h3>Seasons</h3>
                  {open.length > 0 ? (
                    <RequestForm type="tv" tmdbId={item.tmdbId!} back={here} label="Request ticked seasons">
                      <SeasonList seasons={info.seasons} />
                    </RequestForm>
                  ) : (
                    <>
                      <SeasonList seasons={info.seasons} />
                      <p className="muted" data-testid="seasons-all-asked">Every season is in the library or asked for.</p>
                    </>
                  )}
                </section>
              )}
            </div>
          </article>
        )}
      </main>
      <footer className="footer muted">core {state.config.core}</footer>
    </div>
  );
}
