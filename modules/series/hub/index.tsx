// Series in the hub (T-024): the person's Shows library from Jellyfin, and a
// search through Sonarr. The hub draws both and holds the keys (MediaViews).
import type { HubModule } from "@corner/hub";

const series: HubModule = {
  id: "series",
  // A TV on its stand.
  icon: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <rect x="3" y="5" width="18" height="12" rx="2" />
      <path d="M9 21h6M12 17v4" />
    </svg>
  ),
  panels: [
    { id: "search", title: "Find a show", wide: true, render: ({ media }) => media.search("series") },
    { id: "library", title: "Shows", wide: true, render: ({ media }) => media.library("series") },
  ],
};

export default series;
