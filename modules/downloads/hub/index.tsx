// Downloads in the hub (T-025 C): what Sonarr and Radarr are downloading now,
// what is stuck (T-059), what they haven't found yet (T-040), and what came into the library lately. The hub draws both and holds the
// keys (MediaViews). Requests themselves are on search cards and details pages.
// On Home it adds what's downloading now and the person's own requests (T-035).
import type { HubModule } from "@corner/hub";

const downloads: HubModule = {
  id: "downloads",
  // An arrow into a tray.
  icon: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M12 3v12M7 10l5 5 5-5" />
      <path d="M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4" />
    </svg>
  ),
  panels: [
    { id: "queue", title: "Downloading", wide: true, render: ({ media }) => media.downloads() },
    { id: "stuck", title: "Needs a look", wide: true, render: ({ media }) => media.stuck() },
    { id: "looking", title: "Still looking", wide: true, render: ({ media }) => media.looking() },
    { id: "arrived", title: "Arrived lately", wide: true, render: ({ media }) => media.arrivals() },
  ],
  // On Home (T-035, D-031): each left out when it has nothing to show.
  home: [
    { id: "now", title: "Downloading now", wide: true, render: ({ media }) => media.downloadsNow() },
    { id: "requests", title: "Your requests", wide: true, render: ({ media }) => media.yourRequests() },
  ],
};

export default downloads;
