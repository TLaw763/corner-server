import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { downloadFrom, type Activity } from "../core/requests";
import { downloadsNow, StuckList } from "./media";

const none: Activity = { downloading: [], stuck: [], arrived: [], problems: [] };
const stalled = downloadFrom({ id: 1, series: { title: "Bleach", tmdbId: 30984 }, size: 200, sizeleft: 199, status: "warning",
  errorMessage: "The download is stalled with no connections" }, "series")!;
const moving = downloadFrom({ id: 2, series: { title: "Severance" }, size: 10, sizeleft: 5, status: "downloading" }, "series")!;

describe("stuck downloads (T-059)", () => {
  const home = async (a: Partial<Activity>) => renderToStaticMarkup(<>{await downloadsNow(async () => ({ ...none, ...a }))}</>);
  it("Home counts them, also when nothing is downloading, and is left out when there are none", async () => {
    expect(await home({ stuck: [stalled] })).toBe('<p class="muted" data-testid="home-stuck">Nothing right now, but <a href="/?m=downloads">1 needs a look</a>.</p>');
    expect(await home({ stuck: [stalled, stalled], downloading: [moving] })).toContain(" · 2 need a look");
    expect(await downloadsNow(async () => none)).toBeNull();
  });
  it("Downloads says why; only an admin gets the link", async () => {
    const list = async (pages: { tv: string; movie: null } | null, a: Partial<Activity> = { stuck: [stalled] }) =>
      renderToStaticMarkup(await StuckList({ load: async () => ({ ...none, ...a }), pages }));
    const admin = await list({ tv: "http://hub.local:8989/activity/queue", movie: null });
    expect(admin).toContain("1% downloaded");
    expect(admin).toContain("Nobody is sharing it right now.");
    expect(admin).toContain('href="http://hub.local:8989/activity/queue"');
    expect(await list(null)).toContain("An admin can sort it out.");
    expect(await list(null, {})).toContain("Nothing needs a look.");
    expect(await list(null, { problems: ["Sonarr isn't answering right now."] })).toContain("tell right now.");
  });
});
