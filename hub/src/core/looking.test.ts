import { describe, expect, it } from "vitest";
import { ago, allLooking, lookingLine, lookingMovies, lookingShows, noSourcesIn } from "./looking";
import { explain, type MediaEnv } from "./media";

function fakeEnv(routes: Record<string, unknown>): MediaEnv {
  const fetchImpl = (async (input: string | URL) => {
    const url = new URL(String(input));
    const answer = routes[`${url.host}${url.pathname}`];
    if (answer === undefined) throw new TypeError("fetch failed");
    return Response.json(answer);
  }) as typeof fetch;
  const at = (name: string) => ({ base: `http://${name}`, key: "k" });
  return { fetchImpl, jellyfin: at("jf"), sonarr: at("sonarr"), radarr: at("radarr"), seerr: at("seerr") };
}

const series = [{ id: 6, title: "Bleach", tmdbId: 30984 }, { id: 5, title: "Aoashi", tmdbId: 126437 }];
// As Sonarr 4 and Radarr worded it on brook, 2026-12-23.
const allPaused = [
  { source: "IndexerStatusCheck", type: "error", message: "All indexers are unavailable due to failures" },
  { source: "IndexerSearchCheck", type: "warning", message: "All search-capable indexers are temporarily unavailable due to recent indexer errors" },
];
const onePaused = [{ source: "IndexerStatusCheck", type: "warning", message: "Indexers unavailable due to failures: nekoBT (Prowlarr)" }];

describe("what's still being looked for", () => {
  it("gathers a show's missing episodes, with the latest search, without those in the queue", () => {
    const missing = { records: [
      { id: 1, seriesId: 6, lastSearchTime: "2026-12-23T17:20:00Z" },
      { id: 2, seriesId: 6, lastSearchTime: "2026-12-23T17:26:00Z" },
      { id: 3, seriesId: 6 },
      { id: 4, seriesId: 5 },   // downloading: not listed
      { id: 9, seriesId: 99 },  // a show Sonarr no longer lists
    ] };
    expect(lookingShows(missing, series, { records: [{ episodeId: 4 }] })).toEqual([
      { key: "tv:l:6", type: "tv", tmdbId: 30984, title: "Bleach", detail: "3 episodes", lastSearch: "2026-12-23T17:26:00Z", unreleased: false },
    ]);
  });

  it("lists movies, says which aren't out, and leaves out those in the queue", () => {
    const missing = { records: [
      { id: 1, title: "Dune", tmdbId: 438631, isAvailable: true, lastSearchTime: "2026-12-23T17:00:00Z" },
      { id: 2, title: "Later", tmdbId: 2, isAvailable: false },
      { id: 3, title: "Coming in", tmdbId: 3, isAvailable: true },
    ] };
    expect(lookingMovies(missing, { records: [{ movieId: 3 }] }).map((m) => [m.title, m.unreleased])).toEqual([["Dune", false], ["Later", true]]);
  });

  it("survives answers in another shape", () => {
    expect(lookingShows(null, "x", { records: [null, 3] })).toEqual([]);
    expect(lookingMovies({ records: "x" }, undefined)).toEqual([]);
    expect(noSourcesIn(null)).toBe(false);
  });

  it("knows no source works from one that doesn't", () => {
    expect(noSourcesIn(allPaused)).toBe(true);
    expect(noSourcesIn([allPaused[1]])).toBe(true);
    expect(noSourcesIn(onePaused)).toBe(false);
    expect(noSourcesIn([{ source: "AllowedHostsCheck", type: "warning" }])).toBe(false);
  });

  it("both apps, by title; warns only when something is waiting on it", async () => {
    const env = fakeEnv({
      "sonarr/api/v3/wanted/missing": { records: [{ id: 1, seriesId: 6 }] }, "sonarr/api/v3/queue": { records: [] },
      "sonarr/api/v3/series": series, "sonarr/api/v3/health": onePaused,
      "radarr/api/v3/wanted/missing": { records: [{ id: 1, title: "Arrival", tmdbId: 1, isAvailable: true }] }, "radarr/api/v3/queue": { records: [] },
      "radarr/api/v3/health": allPaused,
    });
    const all = await allLooking(env, ["series", "movies"], explain);
    expect(all.items.map((i) => i.title)).toEqual(["Arrival", "Bleach"]);
    expect(all.noSources).toBe(true);
    const idle = fakeEnv({ "radarr/api/v3/wanted/missing": { records: [] }, "radarr/api/v3/queue": { records: [] }, "radarr/api/v3/health": allPaused });
    expect(await allLooking(idle, ["movies"], explain)).toEqual({ items: [], noSources: false, problems: [] });
  });

  it("a show Sonarr has no TMDB id for gets Seerr's (T-058)", async () => {
    const env = fakeEnv({
      "sonarr/api/v3/wanted/missing": { records: [{ id: 1, seriesId: 7 }] }, "sonarr/api/v3/queue": { records: [] },
      "sonarr/api/v3/series": [{ id: 7, title: "Reborn", tvdbId: 80975, tmdbId: 0 }], "sonarr/api/v3/health": [],
      "seerr/api/v1/search": { results: [{ id: 45857, mediaType: "tv" }] },
    });
    expect((await allLooking(env, ["series"], explain)).items.map((i) => i.tmdbId)).toEqual([45857]);
  });

  it("still lists when health can't be read; says so when the app can't be asked", async () => {
    const env = fakeEnv({ "radarr/api/v3/wanted/missing": { records: [{ id: 1, title: "Dune" }] }, "radarr/api/v3/queue": { records: [] } });
    const all = await allLooking(env, ["series", "movies"], explain);
    expect(all.items.map((i) => i.title)).toEqual(["Dune"]);
    expect(all.problems).toEqual(["Sonarr isn't answering right now."]);
  });

  it("says it in plain words", () => {
    const now = Date.parse("2026-12-23T18:00:00Z");
    expect(ago("2026-12-23T17:59:40Z", now)).toBe("just now");
    expect(ago("2026-12-23T18:00:30Z", now)).toBe("just now");   // clocks a little apart
    expect(ago("2026-12-23T17:48:00Z", now)).toBe("12 min ago");
    expect(ago("2026-12-23T15:00:00Z", now)).toBe("3 h ago");
    expect(ago("2026-12-21T17:00:00Z", now)).toBe("2 days ago");
    const l = { key: "k", type: "movie" as const, tmdbId: 1, title: "Dune", detail: null, lastSearch: null, unreleased: false };
    expect(lookingLine(l, now)).toBe("Not searched for yet");
    expect(lookingLine({ ...l, unreleased: true }, now)).toBe("Not out yet");
    expect(lookingLine({ ...l, lastSearch: "2026-12-23T17:48:00Z" }, now)).toBe("Nothing suitable found yet · last searched 12 min ago");
  });
});
