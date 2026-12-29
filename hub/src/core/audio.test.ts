import { describe, expect, it } from "vitest";
import { audioSettings, changeAudio, ensureProfile, isAudio, profileFor, requestChoices, showAudio } from "./audio";
import type { HubJson } from "./config";
import type { MediaEnv } from "./media";

const S = { usual: "japanese", anyProfile: "HD-1080p" } as const;
const PROFILES = [{ id: 4, name: "HD-1080p" }, { id: 7, name: "Anime - English Dub" }, { id: 8, name: "Anime - Japanese" }, { id: 9, name: "Anime - Dual Audio" }];
const SERIES = [
  { id: 1, tmdbId: 10, qualityProfileId: 4, path: "/data/media/tv/Ted" },
  { id: 2, tmdbId: 20, qualityProfileId: 4, path: "/data/media/anime/A" },
  { id: 3, tmdbId: 30, qualityProfileId: 7, path: "/data/media/tv/B" },
  { id: 4, tmdbId: 40, qualityProfileId: 99, path: "/data/media/anime/C" },
];

function fake(put: (body: Record<string, unknown>) => Response = () => Response.json({}), series: object[] = SERIES) {
  const sent: { call: string; body: Record<string, unknown> }[] = [];
  const fetchImpl = (async (input: string | URL, init: RequestInit = {}) => {
    const url = new URL(String(input));
    if (init.method && init.method !== "GET") {
      const body = JSON.parse(String(init.body));
      sent.push({ call: `${init.method} ${url.pathname}`, body });
      return url.host === "seerr" ? put(body) : Response.json({});
    }
    if (url.host === "seerr") {
      if (url.pathname === "/api/v1/tv/500") return new Response(null, { status: 500 });
      return Response.json({ externalIds: { tvdbId: url.pathname === "/api/v1/tv/45857" ? 80975 : 1 } });
    }
    return Response.json(url.pathname.endsWith("qualityprofile") ? PROFILES : series);
  }) as typeof fetch;
  const at = (name: string) => ({ base: `http://${name}`, key: "k" });
  const env: MediaEnv = { fetchImpl, jellyfin: at("jf"), sonarr: at("sonarr"), radarr: at("radarr"), seerr: at("seerr") };
  return { env, sent };
}

const config = (modules: Record<string, Record<string, unknown>>): HubJson => ({
  schema: 1, core: "0.1.0", site: { name: "x" },
  modules: Object.entries(modules).map(([id, settings]) => ({ id, name: id, version: "1", kind: "module", provides: [], settings, hub: null })),
});

describe("audio settings", () => {
  it("come from the anime and series modules, and need both", () => {
    expect(audioSettings(config({ series: { quality: "720p" }, anime: { audio: "dub" } }))).toEqual({ usual: "dub", anyProfile: "HD-720p" });
    expect(audioSettings(config({ series: {}, anime: {} }))).toEqual({ usual: "any", anyProfile: "HD-1080p" });
    expect(audioSettings(config({ series: {} }))).toBeNull();
    expect(audioSettings(config({ anime: {} }))).toBeNull();
  });
  it("the usual choice comes first; 'any' is offered only where it's the usual", () => {
    expect(requestChoices("japanese")).toEqual(["japanese", "dub", "dual"]);
    expect(requestChoices("any")).toEqual(["any", "japanese", "dub", "dual"]);
    expect([isAudio("dub"), isAudio("toString"), isAudio(3)]).toEqual([true, false, false]);
  });
});

describe("a show's audio", () => {
  it("goes by its Sonarr profile, and says whether it's anime", async () => {
    const { env } = fake();
    expect(await showAudio(env, 20, S)).toEqual({ seriesId: 2, audio: "any", anime: true });
    expect(await showAudio(env, 30, S)).toEqual({ seriesId: 3, audio: "dub", anime: true });
    expect(await showAudio(env, 40, S)).toEqual({ seriesId: 4, audio: null, anime: true });
    expect((await showAudio(env, 10, S))?.anime).toBe(false);
    expect(await showAudio(env, 50, S)).toBeNull();
  });
  it("changes only the profile; searches only when asked", async () => {
    const quiet = fake();
    expect(await changeAudio(quiet.env, 20, "dub", false, S)).toBe(true);
    expect(quiet.sent).toEqual([{ call: "PUT /api/v3/series/editor", body: { seriesIds: [2], qualityProfileId: 7 } }]);
    const search = fake();
    await changeAudio(search.env, 20, "japanese", true, S);
    expect(search.sent[1]).toEqual({ call: "POST /api/v3/command", body: { name: "SeriesSearch", seriesId: 2 } });
  });
  it("never touches a show that isn't anime, or that Sonarr doesn't have", async () => {
    const { env, sent } = fake();
    expect(await changeAudio(env, 10, "dub", true, S)).toBe(false);
    expect(await changeAudio(env, 50, "dub", true, S)).toBe(false);
    expect(sent).toEqual([]);
  });
  it("finds a show Sonarr has no TMDB id for by its TheTVDB id (T-058)", async () => {
    const { env } = fake(undefined, [...SERIES, { id: 5, tvdbId: 80975, tmdbId: 0, qualityProfileId: 8, path: "/data/media/anime/Reborn" }]);
    expect(await showAudio(env, 45857, S)).toEqual({ seriesId: 5, audio: "japanese", anime: true });
    expect(await showAudio(env, 999, S)).toBeNull();
    // Seerr failing: can't tell, so not "Sonarr doesn't have it".
    await expect(showAudio(env, 500, S)).rejects.toMatchObject({ service: "Seerr" });
  });
  it("a missing profile is an error, not another audio", async () => {
    await expect(profileFor(fake().env, "any", { ...S, anyProfile: "Gone" })).rejects.toMatchObject({ code: "bad_response" });
  });
});

describe("ensureProfile", () => {
  it("an admin's request has it already: nothing to do", async () => {
    const { env, sent } = fake();
    expect(await ensureProfile(env, { id: 5, profileId: 7 }, [1], 7)).toBe(true);
    expect(sent).toEqual([]);
  });
  it("anyone else's is edited, keeping what Seerr had set", async () => {
    const { env, sent } = fake((b) => Response.json({ id: 5, profileId: b.profileId }));
    expect(await ensureProfile(env, { id: 5, profileId: null, serverId: 0, rootFolder: null, tags: [2] }, [1, 2], 7)).toBe(true);
    expect(sent).toEqual([{ call: "PUT /api/v1/request/5", body: { mediaType: "tv", seasons: [1, 2], profileId: 7, serverId: 0, tags: [2] } }]);
  });
  it("'all' uses the seasons Seerr put in the request", async () => {
    const { env, sent } = fake((b) => Response.json({ profileId: b.profileId }));
    await ensureProfile(env, { id: 5, seasons: [{ seasonNumber: 1 }, { seasonNumber: 2 }] }, "all", 7);
    expect(sent[0].body.seasons).toEqual([1, 2]);
  });
  it("says so when it's too late (already approved)", async () => {
    const { env } = fake(() => Response.json({ message: "Only pending requests can be modified." }, { status: 409 }));
    expect(await ensureProfile(env, { id: 5 }, [1], 7)).toBe(false);
  });
});
