// Movies in the hub (T-024): the person's Movies library from Jellyfin, and a
// search through Radarr. The hub draws both and holds the keys (MediaViews).
import type { HubModule } from "@corner/hub";

const movies: HubModule = {
  id: "movies",
  panels: [
    { id: "search", title: "Find a movie", wide: true, render: ({ media }) => media.search("movies") },
    { id: "library", title: "Movies", wide: true, render: ({ media }) => media.library("movies") },
  ],
};

export default movies;
