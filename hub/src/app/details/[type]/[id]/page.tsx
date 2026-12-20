/**
 * /details/<tv|movie>/<tmdbId> (T-024, Clarence's path, D-010): poster,
 * overview, seasons or runtime, and where to play it in Jellyfin. No adding
 * yet: requests come with the downloads module (D-025).
 */
import { notFound, redirect } from "next/navigation";
import { buildDock } from "../../../../core/deck";
import { hubState } from "../../../../core/hub";
import { details, explain, KIND_OF, kindsOn, mediaEnv, type MediaDetails, type MediaType } from "../../../../core/media";
import { currentUser } from "../../../../core/session";
import { Dock } from "../../../dock";
import { TopBar } from "../../../topbar";
import { jellyfinWeb, playUrl } from "../../../media";

export const dynamic = "force-dynamic";

function facts(d: MediaDetails): string[] {
  const out: string[] = [];
  if (d.year) out.push(String(d.year));
  if (d.seasons) out.push(`${d.seasons} season${d.seasons === 1 ? "" : "s"}`);
  if (d.runtime) out.push(d.type === "tv" ? `about ${d.runtime} min an episode` : `${Math.floor(d.runtime / 60) ? `${Math.floor(d.runtime / 60)} h ` : ""}${d.runtime % 60} min`);
  if (d.by) out.push(d.by);
  return out;
}

export default async function Details({ params }: { params: Promise<{ type: string; id: string }> }) {
  const { type, id } = await params;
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
              {item.inLibrary ? (
                <p className="row">
                  <span className="tag" data-testid="in-library">In your library</span>
                  {play && <a className="button" href={play} data-testid="play-in-jellyfin">Play in Jellyfin</a>}
                </p>
              ) : (
                <p className="muted" data-testid="not-in-library">Not in your library. Adding it comes with the downloads module.</p>
              )}
            </div>
          </article>
        )}
      </main>
      <footer className="footer muted">core {state.config.core}</footer>
    </div>
  );
}
