import { describe, expect, it } from "vitest";
import { episodeLine, HOME_LIMIT, homeCard, homeData, progress } from "./home";
import { MediaError, type MediaEnv } from "./media";

const SHOW = "a".repeat(32), EP = "b".repeat(32), FILM = "c".repeat(32), EP2 = "d".repeat(32);

type Call = { path: string; query: URLSearchParams; headers: Record<string, string> };

function fakeEnv(routes: Record<string, (q: URLSearchParams) => Response>, key = "jk") {
  const calls: Call[] = [];
  const fetchImpl = (async (input: string | URL, init: RequestInit = {}) => {
    const url = new URL(String(input));
    calls.push({ path: url.pathname, query: url.searchParams, headers: init.headers as Record<string, string> });
    const route = routes[url.pathname];
    if (!route) throw new TypeError("fetch failed");
    return route(url.searchParams);
  }) as typeof fetch;
  const env: MediaEnv = {
    fetchImpl,
    jellyfin: { base: "http://jf", key },
    sonarr: { base: "http://sonarr", key: "sk" },
    radarr: { base: "http://radarr", key: "rk" },
    seerr: { base: "http://seerr", key: "ek" },
  };
  return { env, calls };
}

const film = { Id: FILM, Name: "Your Name.", Type: "Movie", ProductionYear: 2016, ProviderIds: { Tmdb: "372058" }, ImageTags: { Primary: "t" }, UserData: { PlayedPercentage: 41.4 } };
const episode = { Id: EP, Name: "Pilot", Type: "Episode", SeriesId: SHOW, SeriesName: "Ted Lasso", SeriesPrimaryImageTag: "t", ParentIndexNumber: 1, IndexNumber: 2, UserData: {} };

describe("Home cards", () => {
  it("progress is 1–99, or null when not started", () => {
    expect(progress({ UserData: { PlayedPercentage: 41.4 } })).toBe(41);
    expect(progress({ UserData: { PlayedPercentage: 0.2 } })).toBeNull();
    expect(progress({ UserData: { PlayedPercentage: 100 } })).toBe(99);
    expect(progress({ UserData: { PlayedPercentage: "50" } })).toBeNull();
    expect(progress({})).toBeNull();
  });

  it("an episode line leaves out what's missing", () => {
    expect(episodeLine({ ParentIndexNumber: 2, IndexNumber: 5, Name: "Away" })).toBe("S2 · E5 · Away");
    expect(episodeLine({ IndexNumber: 5 })).toBe("E5");
    expect(episodeLine({})).toBeNull();
  });

  it("a film links to its details page, with its year and poster", () => {
    expect(homeCard(film, ["movies"])).toEqual({
      key: `jf:${FILM}`, jellyfinId: FILM, kind: "movie", title: "Your Name.", subtitle: "2016",
      poster: `/api/img/jellyfin/${FILM}?maxWidth=300`, percent: 41, detailUrl: "/details/movie/372058",
    });
  });

  it("an episode shows the show's name and poster, and the show's details page when known", () => {
    const card = homeCard(episode, ["series"], new Map([[SHOW, 97546]]))!;
    expect(card).toMatchObject({ kind: "episode", title: "Ted Lasso", subtitle: "S1 · E2 · Pilot", percent: null, detailUrl: "/details/tv/97546" });
    expect(card.poster).toBe(`/api/img/jellyfin/${SHOW}?maxWidth=300`);
    expect(homeCard(episode, ["series"])!.detailUrl).toBeNull();
  });

  it("drops kinds that are off, unknown types and bad ids", () => {
    expect(homeCard(film, ["series"])).toBeNull();
    expect(homeCard(episode, ["movies"])).toBeNull();
    expect(homeCard({ ...film, Type: "Audio" }, ["movies", "series"])).toBeNull();
    expect(homeCard({ ...film, Id: "../x" }, ["movies"])).toBeNull();
    expect(homeCard({ ...film, Name: " " }, ["movies"])).toBeNull();
  });
});

describe("homeData", () => {
  const routes = {
    "/UserItems/Resume": () => Response.json({ Items: [film, episode] }),
    "/Shows/NextUp": () => Response.json({ Items: [{ ...episode, Id: EP2, IndexNumber: 3, Name: "Trent" }] }),
    "/Items/Latest": () => Response.json([{ Id: SHOW, Name: "Ted Lasso", Type: "Series", ProviderIds: { Tmdb: "97546" } }, film]),
    "/Items": () => Response.json({ Items: [{ Id: SHOW, ProviderIds: { Tmdb: "97546" } }] }),
  };

  it("asks Jellyfin as the person, small lists, and fills in the shows' TMDB ids", async () => {
    const { env, calls } = fakeEnv(routes);
    const data = await homeData(env, "u1", ["series", "movies"]);
    expect(data.resume.map((c) => c.title)).toEqual(["Your Name.", "Ted Lasso"]);
    expect(data.resume[1].detailUrl).toBe("/details/tv/97546");
    expect(data.nextUp.map((c) => c.subtitle)).toEqual(["S1 · E3 · Trent"]);
    expect(data.latest.map((c) => c.kind)).toEqual(["series", "movie"]);
    for (const c of calls) {
      expect(c.query.get("userId")).toBe("u1");
      expect(c.headers.authorization).toBe('MediaBrowser Token="jk"');
    }
    expect(calls.find((c) => c.path === "/UserItems/Resume")!.query.get("limit")).toBe(String(HOME_LIMIT));
    expect(calls.find((c) => c.path === "/Items")!.query.get("ids")).toBe(SHOW);
  });

  it("only asks for the kinds that are on, and nothing with none", async () => {
    const { env, calls } = fakeEnv(routes);
    const data = await homeData(env, "u1", ["movies"]);
    expect(calls.map((c) => c.path).sort()).toEqual(["/Items/Latest", "/UserItems/Resume"]);
    expect(calls[0].query.get("includeItemTypes")).toBe("Movie");
    expect(data.resume.map((c) => c.kind)).toEqual(["movie"]);
    const none = fakeEnv(routes);
    expect(await homeData(none.env, "u1", [])).toEqual({ resume: [], nextUp: [], latest: [] });
    expect(none.calls).toEqual([]);
  });

  it("one list failing leaves it empty; all failing says Jellyfin can't be reached", async () => {
    const { env } = fakeEnv({ ...routes, "/Shows/NextUp": () => new Response("", { status: 500 }) });
    const data = await homeData(env, "u1", ["series", "movies"]);
    expect(data.nextUp).toEqual([]);
    expect(data.resume.length).toBe(2);
    await expect(homeData(fakeEnv({}).env, "u1", ["series"])).rejects.toMatchObject({ code: "unreachable", service: "Jellyfin" });
    await expect(homeData(fakeEnv(routes, "").env, "u1", ["series"])).rejects.toBeInstanceOf(MediaError);
  });

  it("movies only: Jellyfin down still says so (Next up isn't asked, so it can't count as an answer)", async () => {
    await expect(homeData(fakeEnv({}).env, "u1", ["movies"])).rejects.toMatchObject({ code: "unreachable" });
    await expect(homeData(fakeEnv(routes, "").env, "u1", ["movies"])).rejects.toMatchObject({ code: "no_key" });
  });

  it("cards still show when the shows' lookup fails, linking to Jellyfin instead", async () => {
    const { env } = fakeEnv({ ...routes, "/Items": () => new Response("", { status: 500 }) });
    const data = await homeData(env, "u1", ["series"]);
    expect(data.resume.map((c) => [c.title, c.detailUrl])).toEqual([["Ted Lasso", null]]);
  });
});
