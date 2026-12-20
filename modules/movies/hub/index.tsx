// Movies in the hub (T-024): the person's Movies library from Jellyfin, and a
// search through Radarr. The hub draws both and holds the keys (MediaViews).
import type { HubModule } from "@corner/hub";

const movies: HubModule = {
  id: "movies",
  // A strip of film.
  icon: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <rect x="4" y="3" width="16" height="18" rx="2" />
      <path d="M8 3v18M16 3v18M4 8h4M4 12h4M4 16h4M16 8h4M16 12h4M16 16h4" />
    </svg>
  ),
  panels: [
    { id: "search", title: "Find a movie", wide: true, render: ({ media }) => media.search("movies") },
    { id: "library", title: "Movies", wide: true, render: ({ media }) => media.library("movies") },
  ],
};

export default movies;
