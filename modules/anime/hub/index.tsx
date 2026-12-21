// Anime in the hub (T-026): the Anime library from Jellyfin, and Sonarr's
// lookup narrowed to anime. The hub draws both and holds the keys (MediaViews).
import type { HubModule } from "@corner/hub";

const anime: HubModule = {
  id: "anime",
  // Clarence's two sparkles.
  icon: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M14 5l1.6 4.4L20 11l-4.4 1.6L14 17l-1.6-4.4L8 11l4.4-1.6z" fill="currentColor" />
      <path d="M6.5 4l.8 2.2L9.5 7l-2.2.8L6.5 10l-.8-2.2L3.5 7l2.2-.8z" fill="currentColor" />
    </svg>
  ),
  panels: [
    { id: "search", title: "Find an anime", wide: true, render: ({ media }) => media.search("anime") },
    { id: "library", title: "Anime", wide: true, render: ({ media }) => media.library("anime") },
  ],
};

export default anime;
