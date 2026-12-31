# anime: anime apart from other shows

Anime with its own folder, Jellyfin library and place in the hub. There is no extra app: Sonarr (the `series` module, needed) keeps it apart by **folder** and **tag**, as on Clarence. Ported from Clarence (T-026).

Turn it on: [install 07](../../docs/install/07-anime.md).

## What `corner up` sets up (setup steps, every run, safe to repeat)
| Step | What it does | Needs |
|---|---|---|
| `sonarr` | Root folder `/data/media/anime`, the tag `anime`, four custom formats that read a release's audio and subtitles from its name, and three quality profiles (below). | nothing |
| `jellyfin` | A Jellyfin library **Anime** (shows) on that folder, with online posters and names and folder watching on. | corner's Jellyfin key (D-024); skipped with a hint until then |

With the [`downloads`](../downloads/README.md) module on, its steps also give anime:
- its own qBittorrent category, **anime** → `downloads/anime`, through a second Sonarr download client that only shows tagged `anime` use;
- its own place in Seerr: a request TMDB calls anime goes to the anime folder, with the tag, series type *Anime* and the profile below.

## Audio
| `audio` | Sonarr profile for new requests | Takes |
|---|---|---|
| `any` (default) | the series module's (`HD-1080p`) | whatever comes first, usually Japanese with subtitles |
| `dub` | `Anime - English Dub` | only releases named as an English dub; it waits until there is one |
| `japanese` | `Anime - Japanese` | no dubs, no dual audio |
| `dual` | `Anime - Dual Audio` | only releases with both |

All three profiles are always made, so the choice can be made per show, in the hub:
- **When requesting:** pick the audio under the seasons; the setting above is the one already ticked. Anyone who can request can pick.
- **Later:** the show's page → **Change audio** (Jellyfin admins). Tick **Look now** to replace the episodes already there; replaced files are deleted.

The choice is for the whole show, and a show has one version of each episode: for both languages pick *Both in one file*. In Sonarr it is the show → Edit → Quality Profile. Changing `audio` only affects later requests. The profiles go by release names: a name that says nothing about a dub counts as Japanese, and some shows never get a dub. All three refuse a release whose name says its subtitles are only in another language, such as `[SUB ITA]` or `[PT-BR]` (T-063, D-035). A name that says nothing about subtitles is still accepted, so a file can turn out to have none, or none in English.

## In the hub
**Anime** in the dock: a search that shows only anime (by TheTVDB's genre), and the anime folder's library. **Series** then leaves that folder out of its library, but its search still finds every show, for anime that isn't marked as such. Anime films stay under Movies.

## Notes
- **Shows already in `tv/` aren't moved.** Move one in Sonarr: Edit → Root Folder `/data/media/anime`, add the tag `anime`, Save, and say yes to moving the files.
- **Indexers:** corner ships no list (D-027). Prowlarr's names for public anime sites go in `[modules.downloads] indexers`.
- **Turning it off:** the folder, library, tag and profiles stay; new anime requests go back to `tv/` at the next `corner up`.
