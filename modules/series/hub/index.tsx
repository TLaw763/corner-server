// Series in the hub (T-024): the person's Shows library from Jellyfin, and a
// search through Sonarr. The hub draws both and holds the keys (MediaViews).
import type { HubModule } from "@corner/hub";

const series: HubModule = {
  id: "series",
  panels: [
    { id: "search", title: "Find a show", wide: true, render: ({ media }) => media.search("series") },
    { id: "library", title: "Shows", wide: true, render: ({ media }) => media.library("series") },
  ],
};

export default series;
