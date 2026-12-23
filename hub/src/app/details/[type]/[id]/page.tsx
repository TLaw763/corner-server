/**
 * /details/<tv|movie>/<tmdbId> (T-024, Clarence's path, D-010): poster,
 * overview, seasons or runtime, and where to play it in Jellyfin. With the
 * downloads module (T-025, D-025): what's become of it, and a Request form
 * (a show's seasons as checkboxes; a plain form, no JavaScript needed).
 */
import { notFound, redirect } from "next/navigation";
import { AUDIO_LABEL, audioSettings, requestChoices, showAudio, type Audio, type ShowAudio } from "../../../../core/audio";
import { buildDock } from "../../../../core/deck";
import { hubState } from "../../../../core/hub";
import { details, explain, KIND_OF, kindsOn, librariesOn, mediaEnv, MediaError, type MediaDetails, type MediaType } from "../../../../core/media";
import { currentUser } from "../../../../core/session";
import { Dock } from "../../../dock";
import { TopBar } from "../../../topbar";
import { jellyfinWeb, LookingNote, playUrl, RequestForm, RequestOutcome, StatusTag } from "../../../media";
import { looking, type LookingList } from "../../../../core/looking";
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

/** Radio buttons for the audio, inside a form (T-039). */
function AudioChoice({ choices, current, legend = "Audio" }: { choices: Audio[]; current: Audio | null; legend?: string }) {
  return (
    <fieldset className="audio-choice" data-testid="audio-choice">
      <legend>{legend}</legend>
      {choices.map((a) => (
        <label key={a}><input type="radio" name="audio" value={a} defaultChecked={a === current} required />{AUDIO_LABEL[a]}</label>
      ))}
    </fieldset>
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
  const on = state.config.modules.map((m) => m.id);
  if (!kindsOn(on).includes(KIND_OF[type as MediaType])) notFound();

  let item: MediaDetails | null = null;
  let problem: string | null = null;
  try {
    item = await details(mediaEnv(), user.id, type as MediaType, Number(id));
  } catch (err) {
    problem = explain(err);
  }
  if (!item && !problem) notFound();
  const kind = item?.anime && librariesOn(on).includes("anime") ? "anime" : KIND_OF[type as MediaType];
  const play = item ? playUrl(await jellyfinWeb(state.config), item.jellyfinId) : null;

  // Requests (T-025): only with the downloads module; Seerr failing never breaks the page.
  const requests = on.includes("downloads");
  let info: RequestInfo | null = null;
  let requestProblem: string | null = null;
  if (item && requests) {
    try {
      info = await requestInfo(mediaEnv(), type as MediaType, Number(id));
    } catch (err) {
      requestProblem = explain(err);
    }
  }
  // What's still missing (T-040). Sonarr or Radarr failing only hides it.
  let wanted: LookingList | null = null;
  if (item && requests) {
    try {
      wanted = await looking(mediaEnv(), KIND_OF[type as MediaType]);
    } catch (err) {
      if (!(err instanceof MediaError)) throw err;
    }
  }
  const missing = wanted?.items.find((x) => x.tmdbId === Number(id));
  // Anime audio (T-039). Sonarr failing only hides it.
  const audio = item && type === "tv" ? audioSettings(state.config) : null;
  let show: ShowAudio | null = null;
  let sonarrKnows = false;
  if (audio) {
    try {
      show = await showAudio(mediaEnv(), Number(id), audio);
      sonarrKnows = true;
    } catch (err) {
      if (!(err instanceof MediaError)) throw err;
    }
  }
  // A show Sonarr has keeps its audio, whatever a later request says.
  const pickAudio = audio && info?.anime && sonarrKnows && !show;
  const outcome = one(query.req);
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
              {requests && <RequestOutcome code={outcome} />}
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
              {missing && <LookingNote item={missing} noSources={wanted!.noSources} />}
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
                      {pickAudio && <AudioChoice choices={requestChoices(audio.usual)} current={audio.usual} />}
                    </RequestForm>
                  ) : (
                    <>
                      <SeasonList seasons={info.seasons} />
                      <p className="muted" data-testid="seasons-all-asked">Every season is in the library or asked for.</p>
                    </>
                  )}
                </section>
              )}
              {show?.anime && (
                <section className="seasons" data-testid="show-audio" data-audio={show.audio ?? "custom"}>
                  <h3>Audio</h3>
                  <p className="muted">{show.audio ? AUDIO_LABEL[show.audio] : "Set by hand in Sonarr"}, for the whole show.</p>
                  {user.isAdmin && (
                    <details>
                      <summary>Change audio</summary>
                      <form method="post" action="/api/audio" className="request-form" data-testid="audio-form">
                        <input type="hidden" name="id" value={id} />
                        <AudioChoice choices={["japanese", "dub", "dual", "any"]} current={show.audio} legend="Change to" />
                        <label><input type="checkbox" name="search" value="1" />Look now for episodes to replace the ones here</label>
                        <p className="muted">Replaced episodes are deleted. Without the tick, episodes already here can still be replaced when a better match comes out.</p>
                        <button type="submit" data-testid="audio-button">Change audio</button>
                      </form>
                    </details>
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
