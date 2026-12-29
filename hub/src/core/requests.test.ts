import { describe, expect, it } from "vitest";
import type { User } from "./auth";
import { explain, MediaError, type MediaEnv } from "./media";
import {
  activity, arrivalFrom, downloadFrom, findSeerrUser, MEDIA_PAGE, myRequests, myRequestStatus, OUTCOMES, queue, queuePercents, requestInfo, requestMedia,
  RequestRefused, seasonChoices, seasonsLabel, seerrUserId, statusFrom, statusIndex, timeLeft,
} from "./requests";

type Call = { method: string; path: string; query: URLSearchParams; headers: Record<string, string>; body: unknown };
type Route = (call: Call) => Response;

function fakeEnv(routes: Record<string, Route>, seerrKey = "ek") {
  const calls: Call[] = [];
  const fetchImpl = (async (input: string | URL, init: RequestInit = {}) => {
    const url = new URL(String(input));
    const call: Call = {
      method: init.method ?? "GET",
      path: `${url.host}${url.pathname}`,
      query: url.searchParams,
      headers: init.headers as Record<string, string>,
      body: init.body ? JSON.parse(String(init.body)) : undefined,
    };
    calls.push(call);
    const route = routes[`${call.method} ${call.path}`];
    if (!route) throw new TypeError("fetch failed");
    return route(call);
  }) as typeof fetch;
  const env: MediaEnv = {
    fetchImpl,
    jellyfin: { base: "http://jf", key: "jk" },
    sonarr: { base: "http://sonarr", key: "sk" },
    radarr: { base: "http://radarr", key: "rk" },
    seerr: { base: "http://seerr", key: seerrKey },
  };
  return { env, calls };
}

const admin: User = { id: "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee", name: "ci", isAdmin: true };
const kid: User = { id: "11111111111111111111111111111111", name: "kid", isAdmin: false };
const users = () => Response.json({ results: [{ id: 1, jellyfinUserId: "aaaaaaaabbbbccccddddeeeeeeeeeeee" }] });
const emptyQueue = () => Response.json({ records: [] });

describe("statusFrom", () => {
  it("names each of Seerr's states, and the queue's percentage while it downloads", () => {
    expect(statusFrom(5, null)?.label).toBe("Available");
    expect(statusFrom(4, null)?.label).toBe("Partly available");
    expect(statusFrom(3, null)?.label).toBe("Requested");
    expect(statusFrom(2, null)?.label).toBe("Waiting for approval");
    expect(statusFrom(3, 41.6)).toEqual({ kind: "downloading", label: "Downloading 42%", percent: 42 });
    expect(statusFrom(4, 120)?.percent).toBe(100);
    expect(statusFrom(2, 50)?.kind).toBe("waiting");   // a queue entry doesn't skip approval
    expect(statusFrom(1, null)).toBeNull();
    expect(statusFrom(undefined, null)).toBeNull();
  });
});

describe("seerrUserId", () => {
  it("finds the person by Jellyfin id, dashes and case ignored", async () => {
    const { env } = fakeEnv({ "GET seerr/api/v1/user": users });
    expect(await seerrUserId(env, admin)).toBe(1);
  });

  it("imports someone Seerr doesn't know yet; a Jellyfin admin becomes a Seerr admin", async () => {
    const { env, calls } = fakeEnv({
      "GET seerr/api/v1/user": users,
      "POST seerr/api/v1/user/import-from-jellyfin": () => Response.json([{ id: 7, jellyfinUserId: kid.id }], { status: 201 }),
      "POST seerr/api/v1/user/9/settings/permissions": () => Response.json({ permissions: 2 }),
    });
    expect(await seerrUserId(env, kid)).toBe(7);
    expect(calls.find((c) => c.path.endsWith("import-from-jellyfin"))?.body).toEqual({ jellyfinUserIds: [kid.id] });
    expect(calls.some((c) => c.path.includes("permissions"))).toBe(false);   // not an admin

    const { env: env2, calls: calls2 } = fakeEnv({
      "GET seerr/api/v1/user": () => Response.json({ results: [] }),
      "POST seerr/api/v1/user/import-from-jellyfin": () => Response.json([{ id: 9, jellyfinUserId: admin.id }], { status: 201 }),
      "POST seerr/api/v1/user/9/settings/permissions": () => Response.json({ permissions: 2 }),
    });
    expect(await seerrUserId(env2, admin)).toBe(9);
    expect(calls2.at(-1)?.body).toEqual({ permissions: 2 });
  });

  it("never acts as another user when the import gives back someone else", async () => {
    const { env, calls } = fakeEnv({
      "GET seerr/api/v1/user": () => Response.json({ results: [] }),
      "POST seerr/api/v1/user/import-from-jellyfin": () => Response.json([{ id: 4, jellyfinUserId: "someone-else" }], { status: 201 }),
    });
    const err = await seerrUserId(env, admin).catch((e) => e);
    expect(err).toBeInstanceOf(RequestRefused);
    expect(err.code).toBe("account");
    expect(calls.some((c) => c.path.includes("permissions"))).toBe(false);
  });

  it("a failed admin promotion is an error, not a quiet ordinary user", async () => {
    const { env } = fakeEnv({
      "GET seerr/api/v1/user": () => Response.json({ results: [] }),
      "POST seerr/api/v1/user/import-from-jellyfin": () => Response.json([{ id: 9, jellyfinUserId: admin.id }], { status: 201 }),
      "POST seerr/api/v1/user/9/settings/permissions": () => Response.json({ message: "no" }, { status: 500 }),
    });
    await expect(seerrUserId(env, admin)).rejects.toMatchObject({ code: "bad_response", service: "Seerr" });
  });

  it("without a key, or before Seerr's owner account, says to set it up", async () => {
    await expect(seerrUserId(fakeEnv({}, "").env, admin)).rejects.toMatchObject({ code: "no_key", service: "Seerr" });
    const err = await seerrUserId(fakeEnv({ "GET seerr/api/v1/user": () => new Response("", { status: 403 }) }).env, admin).catch((e) => e);
    expect(err).toBeInstanceOf(MediaError);
    expect(explain(err)).toContain("corner logins set seerr");
  });
});

describe("requestMedia", () => {
  it("asks Seerr as the person, and says whether it waits for approval", async () => {
    const { env, calls } = fakeEnv({
      "GET seerr/api/v1/user": users,
      "POST seerr/api/v1/request": (c) => Response.json({ id: 3, status: (c.body as { mediaType: string }).mediaType === "movie" ? 2 : 1 }, { status: 201 }),
    });
    expect((await requestMedia(env, admin, "movie", 438631)).status.kind).toBe("requested");
    const sent = calls.at(-1)!;
    expect(sent.headers["x-api-user"]).toBe("1");
    expect(sent.headers["x-api-key"]).toBe("ek");
    expect(sent.body).toEqual({ mediaType: "movie", mediaId: 438631 });
    expect((await requestMedia(env, admin, "tv", 95396, [1, 2])).status.label).toBe("Waiting for approval");
    expect(calls.at(-1)!.body).toEqual({ mediaType: "tv", mediaId: 95396, seasons: [1, 2] });
  });

  it("a show needs seasons; Seerr's refusal comes back in its own words", async () => {
    const { env } = fakeEnv({
      "GET seerr/api/v1/user": users,
      "POST seerr/api/v1/request": () => Response.json({ message: "Request for this media already exists." }, { status: 409 }),
    });
    await expect(requestMedia(env, admin, "tv", 95396, [])).rejects.toMatchObject({ code: "seasons" });
    const err = await requestMedia(env, admin, "movie", 438631).catch((e) => e);
    expect(err).toBeInstanceOf(RequestRefused);
    expect(err.message).toBe("Request for this media already exists.");
    expect(err.code).toBe("exists");
    expect(OUTCOMES[err.code].ok).toBe(false);
  });
});

describe("seasonChoices", () => {
  it("lists seasons without specials, each with what's become of it", () => {
    const seasons = [{ seasonNumber: 0, name: "Specials" }, { seasonNumber: 2, name: "Season 2", episodeCount: 10 },
      { seasonNumber: 1, name: "Season 1", episodeCount: 9 }, { seasonNumber: 3, episodeCount: 8 }];
    const info = { seasons: [{ seasonNumber: 1, status: 5 }], requests: [{ status: 1, seasons: [{ seasonNumber: 2 }] }, { status: 3, seasons: [{ seasonNumber: 3 }] },
      { status: 4, seasons: [{ seasonNumber: 3 }] }, { status: 5, seasons: [{ seasonNumber: 3 }] }] };
    const out = seasonChoices(seasons, info);
    expect(out.map((s) => [s.number, s.name, s.episodes, s.status?.kind ?? null])).toEqual([
      [1, "Season 1", 9, "available"], [2, "Season 2", 10, "waiting"], [3, "Season 3", 8, null],   // declined, failed, completed: free
    ]);
  });
});

describe("requestInfo and statusIndex", () => {
  it("details: Seerr's status with the queue's percentage, and the show's seasons", async () => {
    const { env } = fakeEnv({
      "GET seerr/api/v1/tv/95396": () => Response.json({ seasons: [{ seasonNumber: 1, episodeCount: 9 }], mediaInfo: { status: 3, seasons: [{ seasonNumber: 1, status: 3 }] } }),
      "GET sonarr/api/v3/queue": () => Response.json({ records: [
        { id: 1, series: { title: "Severance", tmdbId: 95396 }, size: 100, sizeleft: 20 },
        { id: 2, series: { title: "Severance", tmdbId: 95396 }, size: 100, sizeleft: 60 },
      ] }),
    });
    const info = await requestInfo(env, "tv", 95396);
    expect(info.status).toEqual({ kind: "downloading", label: "Downloading 60%", percent: 60 });
    expect(info.seasons.map((s) => s.status?.kind)).toEqual(["requested"]);
  });

  it("details: a title Seerr has never seen has no status; the queue failing doesn't matter", async () => {
    const { env } = fakeEnv({ "GET seerr/api/v1/movie/5": () => Response.json({ message: "nope" }, { status: 404 }) });
    expect(await requestInfo(env, "movie", 5)).toEqual({ status: null, seasons: [], anime: false });
  });

  it("search cards: one status per title Seerr knows", async () => {
    const { env } = fakeEnv({
      "GET seerr/api/v1/media": () => Response.json({ results: [
        { tmdbId: 438631, mediaType: "movie", status: 2 }, { tmdbId: 95396, mediaType: "tv", status: 5 }, { tmdbId: 1, mediaType: "tv", status: 1 },
      ] }),
      "GET sonarr/api/v3/queue": emptyQueue,
      "GET radarr/api/v3/queue": emptyQueue,
    });
    const index = await statusIndex(env);
    expect(index.get("movie:438631")?.label).toBe("Waiting for approval");
    expect(index.get("tv:95396")?.label).toBe("Available");
    expect(index.has("tv:1")).toBe(false);
  });

  it("search cards: reads every page Seerr has, not just the first", async () => {
    const skips: number[] = [];
    const { env } = fakeEnv({
      "GET seerr/api/v1/media": (c) => {
        const skip = Number(c.query.get("skip"));
        skips.push(skip);
        const count = skip === 0 ? MEDIA_PAGE : 1;   // a full first page, then one more
        return Response.json({ results: Array.from({ length: count }, (_, i) => ({ tmdbId: skip + i + 1, mediaType: "movie", status: 5 })) });
      },
      "GET sonarr/api/v3/queue": emptyQueue,
      "GET radarr/api/v3/queue": emptyQueue,
    });
    const index = await statusIndex(env);
    expect(skips).toEqual([0, MEDIA_PAGE]);
    expect(index.get(`movie:${MEDIA_PAGE + 1}`)?.label).toBe("Available");
  });
});

describe("downloads and arrivals", () => {
  it("timeLeft reads the apps' d.hh:mm:ss", () => {
    expect(timeLeft("00:12:30")).toBe("13 min left");
    expect(timeLeft("01:02:00")).toBe("1 h 2 min left");
    expect(timeLeft("2.03:00:00")).toBe("2 d 3 h left");
    expect(timeLeft("00:00:20")).toBe("under a minute left");
    expect(timeLeft("soon")).toBeNull();
  });

  it("a queue entry: title, episode, percentage and a state in plain words", () => {
    const d = downloadFrom({ id: 4, series: { title: "Severance", tmdbId: 95396 }, episode: { seasonNumber: 1, episodeNumber: 2, title: "Half Loop" },
      size: 1000, sizeleft: 250, timeleft: "00:05:00", status: "downloading", trackedDownloadState: "downloading", trackedDownloadStatus: "ok" }, "series");
    expect(d).toMatchObject({ title: "Severance", detail: "S01E02 · Half Loop", percent: 75, left: "5 min left", label: "Downloading", tmdbId: 95396 });
    expect(downloadFrom({ movie: { title: "Dune" }, size: 10, sizeleft: 0, trackedDownloadState: "importPending" }, "movies")?.label).toBe("Moving into the library");
    expect(downloadFrom({ movie: { title: "Dune" }, status: "queued" }, "movies")).toMatchObject({ state: "queued", percent: 0, left: null });
    expect(downloadFrom({ movie: { title: "Dune" }, trackedDownloadStatus: "warning" }, "movies")?.label).toBe("Needs a look");
    expect(downloadFrom({}, "movies")).toBeNull();
  });

  it("an arrival keeps its date only when it is one", () => {
    expect(arrivalFrom({ id: 1, movie: { title: "Dune", tmdbId: 438631 }, date: "2026-12-20T10:00:00Z" }, "movies"))
      .toMatchObject({ title: "Dune", date: "2026-12-20T10:00:00Z", tmdbId: 438631 });
    expect(arrivalFrom({ movie: { title: "Dune" }, date: "yesterday" }, "movies")?.date).toBeNull();
  });

  it("says why a download needs a look, in the app's own words (T-040)", () => {
    const stuck = { series: { title: "Aoashi" }, status: "completed", trackedDownloadState: "importPending", trackedDownloadStatus: "warning",
      statusMessages: [{ title: "x.mkv", messages: ["Episode 1x04 was not found in the grabbed release"] }, null, { messages: ["Episode 1x04 was not found in the grabbed release"] }] };
    expect(downloadFrom(stuck, "series")).toMatchObject({ state: "attention", why: "Episode 1x04 was not found in the grabbed release" });
    expect(downloadFrom({ movie: { title: "Dune" }, status: "failed", errorMessage: "Disk full" }, "movies")?.why).toBe("Disk full");
    expect(downloadFrom({ movie: { title: "Dune" }, status: "failed" }, "movies")?.why).toBe("The app doesn't say why.");
    expect(downloadFrom({ movie: { title: "Dune" }, status: "downloading" }, "movies")?.why).toBeNull();
  });

  it("a show Sonarr has no TMDB id for gets Seerr's, or none (T-058)", async () => {
    const { env, calls } = fakeEnv({
      "GET sonarr/api/v3/queue": () => Response.json({ records: [
        { id: 1, series: { title: "Reborn", tvdbId: 80975, tmdbId: 0 }, size: 10, sizeleft: 5 },
        { id: 2, series: { title: "Reborn", tvdbId: 80975, tmdbId: 0 }, size: 10, sizeleft: 10 },
        { id: 3, series: { title: "Digimon", tvdbId: 459436, tmdbId: 0 }, size: 10, sizeleft: 10 }] }),
      "GET seerr/api/v1/search": (c) => Response.json({ results: c.query.get("query") === "tvdb:80975" ? [{ id: 45857, mediaType: "tv" }] : [] }),
    });
    expect((await queue(env, "series")).map((d) => d.tmdbId)).toEqual([45857, 45857, null]);
    expect([...await queuePercents(env, "series")]).toEqual([[45857, 25]]);
    expect(calls.filter((c) => c.path === "seerr/api/v1/search")).toHaveLength(2);   // once per show
  });

  it("stuck ones are listed apart, in plain words, and don't count as progress (T-059)", async () => {
    const at = (id: number, more: object) => ({ id, series: { title: "Bleach", tmdbId: 30984 }, episode: { seasonNumber: 17, episodeNumber: id }, size: 200, sizeleft: 0, ...more });
    const importing = { status: "completed", trackedDownloadState: "importPending", trackedDownloadStatus: "warning" };
    // Worded as on brook, 2026-12-29.
    const have = "Not an upgrade for existing episode file(s). Existing quality: WEBDL-1080p. New Quality HDTV-1080p.";
    const { env } = fakeEnv({
      "GET sonarr/api/v3/queue": () => Response.json({ records: [
        at(24, { sizeleft: 199, status: "warning", trackedDownloadStatus: "ok", errorMessage: "The download is stalled with no connections" }),
        at(23, { ...importing, statusMessages: [{ messages: [have] }] }),
        at(25, { ...importing, statusMessages: [{ messages: ["Not a quality revision upgrade for existing episode file(s)", have] }] }),
        at(26, { ...importing, statusMessages: [{ messages: [have, "Sample"] }] }),
        at(27, { sizeleft: 100, status: "downloading" })] }),
      "GET sonarr/api/v3/history": emptyQueue,
    });
    const a = await activity(env, ["series"], explain);
    expect(a.downloading.map((d) => d.detail)).toEqual(["S17E27"]);
    const already = "Already in the library in the same or better quality, so this copy wasn't used.";
    expect(a.stuck.map((d) => [d.detail, d.reason])).toEqual([["S17E23", already],
      ["S17E24", "Nobody is sharing it right now. It carries on by itself if someone does."], ["S17E25", already], ["S17E26", null]]);
    expect(a.stuck[3].why).toBe(`${have} Sample`);
    expect([...await queuePercents(env, "series")]).toEqual([[30984, 50]]);
    expect(a.stuck.map((d) => d.finished)).toEqual([true, false, true, true]);
  });

  it("tells finished from nearly there, and a moving one from a stuck one (T-059)", () => {
    const entry = (more: object) => downloadFrom({ series: { title: "A" }, size: 1000, ...more }, "series");
    expect(entry({ sizeleft: 4, status: "warning", errorMessage: "The download is stalled with no connections" }))
      .toMatchObject({ state: "attention", finished: false, percent: 99 });
    expect(entry({ sizeleft: 600, status: "downloading", trackedDownloadState: "downloading", trackedDownloadStatus: "warning" }))
      .toMatchObject({ state: "downloading", percent: 40 });
    expect(entry({ size: 0, status: "completed", trackedDownloadState: "importBlocked", trackedDownloadStatus: "warning" }))
      .toMatchObject({ state: "attention", finished: true });
    // Half a season pack: the reason that has only a title counts too.
    const pack = entry({ sizeleft: 0, status: "completed", trackedDownloadStatus: "warning", statusMessages: [
      { title: "One or more episodes expected in this release were not imported or missing from the release", messages: [] },
      { title: "e01.mkv", messages: ["Not an upgrade for existing episode file(s)."] }] });
    expect(pack).toMatchObject({ reason: null });
    expect(pack?.why).toContain("One or more episodes expected");
  });

  it("activity: both apps, newest first; one app failing is said, not fatal", async () => {
    const { env } = fakeEnv({
      "GET sonarr/api/v3/queue": () => Response.json({ records: [{ id: 1, series: { title: "A" }, size: 10, sizeleft: 9 }] }),
      "GET sonarr/api/v3/history": () => Response.json({ records: [{ id: 1, series: { title: "Old" }, date: "2026-12-01T00:00:00Z" }, { id: 2, series: { title: "New" }, date: "2026-12-20T00:00:00Z" }] }),
      "GET radarr/api/v3/queue": () => new Response("", { status: 401 }),
    });
    const a = await activity(env, ["series", "movies"], explain);
    expect(a.downloading.map((d) => d.title)).toEqual(["A"]);
    expect(a.arrived.map((d) => d.title)).toEqual(["New", "Old"]);
    expect(a.problems).toEqual(["The hub has no working Radarr key. On the server: corner up."]);
  });
});

describe("the person's own requests (Home, T-035)", () => {
  it("labels seasons as a run, a list or one", () => {
    expect(seasonsLabel([2])).toBe("Season 2");
    expect(seasonsLabel([3, 1, 2])).toBe("Seasons 1–3");
    expect(seasonsLabel([1, 3, 3])).toBe("Seasons 1, 3");
    expect(seasonsLabel([0, -1])).toBeNull();
    expect(seasonsLabel([])).toBeNull();
  });

  it("puts the request's own state first, then the title's", () => {
    expect(myRequestStatus(1, 2, null).kind).toBe("waiting");
    expect(myRequestStatus(3, 3, null)).toEqual({ kind: "declined", label: "Not approved" });
    expect(myRequestStatus(2, 3, 40)).toEqual({ kind: "downloading", label: "Downloading 40%", percent: 40 });
    expect(myRequestStatus(2, 5, null).kind).toBe("available");
    expect(myRequestStatus(2, null, null)).toEqual({ kind: "requested", label: "Requested" });
    // Seerr couldn't hand it on (FAILED 4); COMPLETED 5 with no media status left.
    expect(myRequestStatus(4, 2, null)).toEqual({ kind: "failed", label: "Didn't go through" });
    expect(myRequestStatus(5, null, null).kind).toBe("available");
  });

  it("finds the person in Seerr without making them", async () => {
    const { env, calls } = fakeEnv({ "GET seerr/api/v1/user": users });
    expect(await findSeerrUser(env, admin)).toBe(1);
    expect(await findSeerrUser(env, kid)).toBeNull();
    expect(calls.every((c) => c.method === "GET")).toBe(true);
  });

  it("lists only this person's requests, newest first, with titles and progress", async () => {
    const { env, calls } = fakeEnv({
      "GET seerr/api/v1/user": users,
      "GET seerr/api/v1/request": () => Response.json({ results: [
        { id: 9, status: 2, createdAt: "2026-12-20T19:00:00Z", requestedBy: { id: 1 }, media: { tmdbId: 97546, mediaType: "tv", status: 3 }, seasons: [{ seasonNumber: 1 }, { seasonNumber: 2 }] },
        { id: 8, status: 1, requestedBy: { id: 1 }, media: { tmdbId: 372058, mediaType: "movie", status: 2 } },
        { id: 7, status: 2, requestedBy: { id: 5 }, media: { tmdbId: 1, mediaType: "movie", status: 3 } },   // someone else's: never shown
        { id: 6, status: 2, requestedBy: { id: 1 }, media: { tmdbId: 2, mediaType: "movie", status: 5 } },
      ] }),
      "GET seerr/api/v1/tv/97546": () => Response.json({ name: "Ted Lasso" }),
      "GET seerr/api/v1/movie/372058": () => Response.json({ title: "Your Name." }),
      "GET seerr/api/v1/movie/2": () => new Response("{}", { status: 500 }),
      "GET sonarr/api/v3/queue": () => Response.json({ records: [{ series: { tmdbId: 97546 }, size: 100, sizeleft: 75, status: "downloading", title: "x" }] }),
      "GET radarr/api/v3/queue": emptyQueue,
    });
    const list = await myRequests(env, admin);
    const asked = calls.find((c) => c.path === "seerr/api/v1/request")!;
    expect(asked.query.get("requestedBy")).toBe("1");
    expect(asked.headers["x-api-user"]).toBeUndefined();
    expect(list.map((r) => [r.key, r.title, r.seasons, r.status.kind])).toEqual([
      ["request:9", "Ted Lasso", "Seasons 1–2", "downloading"],
      ["request:8", "Your Name.", null, "waiting"],
      ["request:6", "A movie", null, "available"],
    ]);
    expect(list[0].status.percent).toBe(25);
  });

  it("has none for someone Seerr doesn't know, and asks nothing more", async () => {
    const { env, calls } = fakeEnv({ "GET seerr/api/v1/user": users });
    expect(await myRequests(env, kid)).toEqual([]);
    expect(calls.map((c) => c.path)).toEqual(["seerr/api/v1/user"]);
  });

  it("says so when Seerr can't be asked", async () => {
    const { env } = fakeEnv({}, "");
    await expect(myRequests(env, admin)).rejects.toBeInstanceOf(MediaError);
  });
});
