import { describe, expect, it } from "vitest";
import {
  cardFromJellyfin, details, explain, isAnime, kindsOn, librariesOn, library, MediaError, mediaEnv, posterUrl, search, SEARCH_LIMIT, type MediaEnv,
} from "./media";

const JF = "0123456789abcdef0123456789abcdef";
const JF2 = "fedcba9876543210fedcba9876543210";

type Call = { url: URL; headers: Record<string, string> };
function fakeEnv(routes: Record<string, (url: URL) => Response>, keys = { jellyfin: "jk", sonarr: "sk", radarr: "rk" }) {
  const calls: Call[] = [];
  const fetchImpl = (async (input: string | URL, init: RequestInit = {}) => {
    const url = new URL(String(input));
    calls.push({ url, headers: init.headers as Record<string, string> });
    const route = routes[`${url.host}${url.pathname}`];
    if (!route) throw new TypeError("fetch failed");
    return route(url);
  }) as typeof fetch;
  const env: MediaEnv = {
    fetchImpl,
    jellyfin: { base: "http://jf", key: keys.jellyfin },
    sonarr: { base: "http://sonarr", key: keys.sonarr },
    radarr: { base: "http://radarr", key: keys.radarr },
    seerr: { base: "http://seerr", key: "" },
  };
  return { env, calls };
}

const jfItems = (...items: object[]) => () => Response.json({ Items: items, TotalRecordCount: items.length });
const severance = { title: "Severance", year: 2022, tmdbId: 95396, tvdbId: 371980, network: "Apple TV", runtime: 49, status: "continuing",
  overview: "Mark leads a team.", genres: ["Drama", "Mystery"], seasons: [{ seasonNumber: 0 }, { seasonNumber: 1 }, { seasonNumber: 2 }],
  remotePoster: "https://artworks.thetvdb.com/banners/v4/series/371980/posters/a.jpg" };
const dune = { title: "Dune", year: 2021, tmdbId: 438631, studio: "Legendary Pictures", runtime: 155, status: "released",
  images: [{ coverType: "poster", remoteUrl: "https://image.tmdb.org/t/p/original/d5.jpg" }] };

describe("mediaEnv", () => {
  it("reads keys and URLs from the env, with the compose service names as defaults", () => {
    const env = mediaEnv({ JELLYFIN_API_KEY: "j", SONARR_API_KEY: "s", RADARR_URL: "http://r:1/" });
    expect(env.jellyfin.key).toBe("j");
    expect(env.sonarr).toEqual({ base: "http://sonarr:8989", key: "s" });
    expect(env.radarr).toEqual({ base: "http://r:1", key: "" });
  });
});

describe("kindsOn", () => {
  it("keeps only series and movies that are turned on", () => {
    expect(kindsOn(["core", "movies", "example-web"])).toEqual(["movies"]);
    expect(kindsOn(["series", "movies"])).toEqual(["series", "movies"]);
  });
});

describe("cardFromJellyfin", () => {
  it("maps an item with a TMDB id to a details link and a proxied poster", () => {
    expect(cardFromJellyfin({ Id: JF, Name: "Severance", ProductionYear: 2022, ProviderIds: { Tmdb: "95396" }, ImageTags: { Primary: "t" } }, "tv")).toEqual({
      key: "tv:95396", type: "tv", tmdbId: 95396, jellyfinId: JF, title: "Severance", year: 2022,
      poster: `/api/img/jellyfin/${JF}?maxWidth=300`, inLibrary: true, detailUrl: "/details/tv/95396",
    });
  });
  it("an item without a TMDB id or poster has no details link or poster", () => {
    const card = cardFromJellyfin({ Id: JF, Name: "Home video" }, "movie");
    expect(card).toMatchObject({ key: `jf:${JF}`, tmdbId: null, poster: null, detailUrl: null });
  });
  it("drops items whose id isn't a Jellyfin id, or with no name", () => {
    expect(cardFromJellyfin({ Id: "../../etc", Name: "x" }, "tv")).toBeNull();
    expect(cardFromJellyfin({ Id: JF, Name: " " }, "tv")).toBeNull();
  });
});

describe("posterUrl", () => {
  it("asks TMDB for a card-sized poster, not the original", () => {
    expect(posterUrl(dune)).toBe("https://image.tmdb.org/t/p/w342/d5.jpg");
  });
  it("keeps TheTVDB posters", () => {
    expect(posterUrl(severance)).toBe(severance.remotePoster);
  });
  it("refuses http, other hosts and junk", () => {
    expect(posterUrl({ remotePoster: "http://image.tmdb.org/t/p/original/a.jpg" })).toBeNull();
    expect(posterUrl({ remotePoster: "https://evil.example/a.jpg" })).toBeNull();
    expect(posterUrl({ remotePoster: "javascript:alert(1)" })).toBeNull();
    expect(posterUrl({})).toBeNull();
  });
});

describe("library", () => {
  it("asks Jellyfin for the person's items of one type, with the hub's key", async () => {
    const { env, calls } = fakeEnv({ "jf/Items": jfItems({ Id: JF, Name: "Dune", ProviderIds: { Tmdb: "438631" } }, { Id: "bad", Name: "x" }) });
    const cards = await library(env, "user-1", "movies");
    expect(cards.map((c) => c.title)).toEqual(["Dune"]);
    expect(calls[0].url.searchParams.get("userId")).toBe("user-1");
    expect(calls[0].url.searchParams.get("IncludeItemTypes")).toBe("Movie");
    expect(calls[0].headers.authorization).toBe('MediaBrowser Token="jk"');
  });
  it("series means Jellyfin's Series", async () => {
    const { env, calls } = fakeEnv({ "jf/Items": jfItems() });
    expect(await library(env, "u", "series")).toEqual([]);
    expect(calls[0].url.searchParams.get("IncludeItemTypes")).toBe("Series");
  });
  it("no key: no call, a no_key error", async () => {
    const { env, calls } = fakeEnv({}, { jellyfin: "", sonarr: "s", radarr: "r" });
    await expect(library(env, "u", "series")).rejects.toMatchObject({ code: "no_key", service: "Jellyfin" });
    expect(calls).toHaveLength(0);
  });
  it("a key Jellyfin refuses is a no_key error; down is unreachable; junk is bad_response", async () => {
    await expect(library(fakeEnv({ "jf/Items": () => new Response(null, { status: 401 }) }).env, "u", "series")).rejects.toMatchObject({ code: "no_key" });
    await expect(library(fakeEnv({}).env, "u", "series")).rejects.toMatchObject({ code: "unreachable" });
    await expect(library(fakeEnv({ "jf/Items": () => new Response("<html>") }).env, "u", "series")).rejects.toMatchObject({ code: "bad_response" });
  });
});

describe("anime (T-026)", () => {
  const shows = jfItems(
    { Id: JF, Name: "Severance", Path: "/data/media/tv/Severance" },
    { Id: JF2, Name: "Frieren", Path: "/data/media/anime/Frieren" },
  );
  const titles = async (kind: "series" | "anime", apart?: boolean) =>
    (await library(fakeEnv({ "jf/Items": shows }).env, "u", kind, apart)).map((c) => c.title);
  it("is a library only with series on", () => {
    expect(librariesOn(["series", "anime"])).toEqual(["series", "anime"]);
    expect(librariesOn(["anime", "movies"])).toEqual(["movies"]);
    expect(kindsOn(["series", "anime"])).toEqual(["series"]);
  });
  it("shows its own folder; Shows leaves that out only when anime is on", async () => {
    expect(await titles("anime")).toEqual(["Frieren"]);
    expect(await titles("series", true)).toEqual(["Severance"]);
    expect(await titles("series")).toEqual(["Severance", "Frieren"]);
  });
  it("goes by TheTVDB's genre, or Japanese animation", () => {
    expect(isAnime({ genres: ["Anime"] })).toBe(true);
    expect(isAnime({ genres: ["Animation"], originalLanguage: { name: "Japanese" } })).toBe(true);
    expect(isAnime({ genres: ["Animation"], originalLanguage: { name: "English" } })).toBe(false);
    expect(isAnime({ genres: ["Drama"], originalLanguage: { name: "Japanese" } })).toBe(false);
    expect(isAnime({})).toBe(false);
  });
  it("searches Sonarr and keeps only anime", async () => {
    const { env, calls } = fakeEnv({
      "sonarr/api/v3/series/lookup": () => Response.json([severance, { title: "Frieren", tmdbId: 209867, tvdbId: 424536, genres: ["Anime"] }]),
      "jf/Items": shows,
    });
    expect((await search(env, "u", "anime", "x")).map((c) => c.key)).toEqual(["tv:209867"]);
    expect(calls.find((c) => c.url.host === "sonarr")!.headers["x-api-key"]).toBe("sk");
  });
});

describe("timeouts", () => {
  it("a service that never answers is unreachable after the timeout", async () => {
    const { env } = fakeEnv({});
    env.timeoutMs = 20;
    env.fetchImpl = ((_url: string, init: RequestInit) => new Promise((_resolve, reject) => {
      init.signal?.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError")));
    })) as unknown as typeof fetch;
    await expect(library(env, "u", "series")).rejects.toMatchObject({ code: "unreachable" });
  });
});

describe("search", () => {
  const routes = {
    "sonarr/api/v3/series/lookup": () => Response.json([severance, severance, { title: "No ids" }, { year: 2020 }]),
    "jf/Items": jfItems({ Id: JF, Name: "Severance", ProviderIds: { Tmdb: "95396" } }),
  };
  it("uses Sonarr's lookup with its key, marks what's in the library, drops repeats and nameless items", async () => {
    const { env, calls } = fakeEnv(routes);
    const cards = await search(env, "u", "series", "  severance ");
    expect(cards.map((c) => [c.title, c.inLibrary, c.jellyfinId])).toEqual([["Severance", true, JF], ["No ids", false, null]]);
    const lookup = calls.find((c) => c.url.host === "sonarr")!;
    expect(lookup.url.searchParams.get("term")).toBe("severance");
    expect(lookup.headers["x-api-key"]).toBe("sk");
    expect(cards[1].detailUrl).toBeNull();
  });
  it("shows Sonarr knows only by TheTVDB id: matched on it, kept apart by id, no details link", async () => {
    const { env } = fakeEnv({
      "sonarr/api/v3/series/lookup": () => Response.json([
        { title: "Ghosts", year: 2019, tvdbId: 1, tmdbId: 0 }, { title: "Ghosts", year: 2021, tvdbId: 2 }, { title: "Ghosts", year: 2021, tvdbId: 2 },
      ]),
      "jf/Items": jfItems({ Id: JF, Name: "Ghosts", ProviderIds: { Tvdb: "2" } }),
    });
    const cards = await search(env, "u", "series", "ghosts");
    expect(cards.map((c) => [c.key, c.inLibrary, c.detailUrl])).toEqual([["tv:tvdb:1", false, null], ["tv:tvdb:2", true, null]]);
    expect(cards[1].jellyfinId).toBe(JF);
  });
  it("an empty query calls nothing", async () => {
    const { env, calls } = fakeEnv(routes);
    expect(await search(env, "u", "series", "   ")).toEqual([]);
    expect(calls).toHaveLength(0);
  });
  it("still works when Jellyfin is down (nothing marked)", async () => {
    const { env } = fakeEnv({ "sonarr/api/v3/series/lookup": routes["sonarr/api/v3/series/lookup"] });
    expect((await search(env, "u", "series", "sev"))[0].inLibrary).toBe(false);
  });
  it(`returns at most ${SEARCH_LIMIT}`, async () => {
    const many = Array.from({ length: 40 }, (_, i) => ({ title: `M${i}`, tmdbId: i + 1 }));
    const { env } = fakeEnv({ "radarr/api/v3/movie/lookup": () => Response.json(many), "jf/Items": jfItems() });
    expect(await search(env, "u", "movies", "m")).toHaveLength(SEARCH_LIMIT);
  });
  it("no Radarr key: a no_key error for Radarr", async () => {
    const { env } = fakeEnv({}, { jellyfin: "j", sonarr: "s", radarr: "" });
    await expect(search(env, "u", "movies", "dune")).rejects.toMatchObject({ code: "no_key", service: "Radarr" });
  });
});

describe("details", () => {
  it("a show: Sonarr by tmdb:<id>, seasons without specials, the library's poster when it's there", async () => {
    const { env, calls } = fakeEnv({
      "sonarr/api/v3/series/lookup": () => Response.json([severance]),
      "jf/Items": jfItems({ Id: JF2, Name: "Severance", ProviderIds: { Tmdb: "95396" } }),
    });
    const d = await details(env, "u", "tv", 95396);
    expect(calls.find((c) => c.url.host === "sonarr")!.url.searchParams.get("term")).toBe("tmdb:95396");
    expect(d).toMatchObject({ title: "Severance", seasons: 2, runtime: 49, by: "Apple TV", inLibrary: true, jellyfinId: JF2,
      poster: `/api/img/jellyfin/${JF2}?maxWidth=480`, genres: ["Drama", "Mystery"] });
  });
  it("a movie: Radarr's tmdb lookup (one object), no seasons, studio, TMDB poster when not in the library", async () => {
    const { env, calls } = fakeEnv({ "radarr/api/v3/movie/lookup/tmdb": () => Response.json(dune), "jf/Items": jfItems() });
    const d = await details(env, "u", "movie", 438631);
    expect(calls.find((c) => c.url.host === "radarr")!.url.searchParams.get("tmdbId")).toBe("438631");
    expect(d).toMatchObject({ seasons: null, by: "Legendary Pictures", inLibrary: false, poster: "https://image.tmdb.org/t/p/w342/d5.jpg" });
  });
  it("null when the lookup answers something else", async () => {
    const { env } = fakeEnv({ "sonarr/api/v3/series/lookup": () => Response.json([{ ...severance, tmdbId: 1 }]), "jf/Items": jfItems() });
    expect(await details(env, "u", "tv", 95396)).toBeNull();
    const empty = fakeEnv({ "radarr/api/v3/movie/lookup/tmdb": () => Response.json({}), "jf/Items": jfItems() });
    expect(await details(empty.env, "u", "movie", 5)).toBeNull();
  });
  it("Radarr's 404 for an unknown id is null (a 404 page); a 500 is an error", async () => {
    const { env } = fakeEnv({ "radarr/api/v3/movie/lookup/tmdb": () => new Response(null, { status: 404 }), "jf/Items": jfItems() });
    expect(await details(env, "u", "movie", 5)).toBeNull();
    const down = fakeEnv({ "radarr/api/v3/movie/lookup/tmdb": () => new Response(null, { status: 500 }), "jf/Items": jfItems() });
    await expect(details(down.env, "u", "movie", 5)).rejects.toBeInstanceOf(MediaError);
  });
});

describe("explain", () => {
  it("tells the owner what to run for a missing key, and never shows a key", () => {
    expect(explain(new MediaError("no_key", "Jellyfin"))).toContain("corner logins set jellyfin");
    expect(explain(new MediaError("no_key", "Sonarr"))).toContain("corner up");
    expect(explain(new MediaError("unreachable", "Radarr"))).toBe("Radarr isn't answering right now.");
    expect(explain(new Error("secret"))).toBe("Something went wrong.");
  });
});
