# Slice plan: T-034 `reading` module, with our own reader

> Approved 2026-12-24 (owner: "reading plan looks good"). Phase 2, first module after Phase 1's gate. Versions and endpoints below were read from the projects' releases and source on 2026-12-24; nothing has been run yet.

- **Tracker items / phase:** T-034 (library), T-043 (reader), T-044 (optional fetcher) · Phase 2
- **Decisions it depends on:** D-026 (amended 2026-12-24), D-033 (fetcher), D-010, D-022
- **Branches:** `feat/T-034-reading`, `feat/T-043-reader`

## Behaviour
- **Before:** no manga or manhwa on the server.
- **After:** with `reading` on, the dock has **Reading**: covers, Continue reading, and a reader inside the hub that works on phone, tablet and desktop. With it off, there's no trace of it in the hub and nothing of it runs.

## Options looked at
| | Kavita 0.9.2 | Komga 1.30.3 | Suwayomi 2.4 |
|---|---|---|---|
| Is | library server | library server | runs source extensions, downloads chapters |
| Download size (amd64) | about 214 MB | about 256 MB | about 690 MB |
| Runs on | .NET | Java | Java + browser parts |
| Formats | comics, EPUB, PDF | comics, EPUB, PDF | its own downloads, can save CBZ |
| Licence | GPL-3.0 | MIT | MPL-2.0 |

**Library: Kavita, as D-026 said.** It's the smallest, has separate manga and book library types, and its whole first run can be scripted (`Account/register`, `Library/create`, `Account/create-auth-key`), so no setup screens. Komga is a sound second choice if Kavita runs badly on brook.

## How the reader is built
| Option | Results in |
|---|---|
| A. Link out to Kavita's reader | Quick, but a second app, second login, different look |
| **B. Our reader in the hub, Kavita behind it (chosen)** | One app and one login. Kavita does the scanning, unpacking and covers; we build only the reading screen |
| C. Our reader and our own library | Rebuilds what Kavita already does well |

It has to be a **built-in** module: a plugin can't see the media folder and can't reliably tell who is signed in (T-031).

**The reader (T-043):**
- **Manga:** one or two pages, right to left. **Manhwa:** one continuous vertical strip with no gaps. Chosen per series, guessed from page shape, always changeable.
- Tap zones, swipe and arrow keys; fit to width or height; the bars hide while reading.
- The next pages load ahead, and the next chapter follows on without going back to a list.
- Continues where you stopped, on any device; mark read or unread; **Continue reading** on Home.
- Works in the hub's light and dark modes, with a plain black reading background as an option.

## Changes
| Area | Files | What changes |
|---|---|---|
| module | `modules/reading/{module.toml,compose.yml}` | Kavita, pinned; media folders `manga`, `manhwa`, `comics`, `books`, mounted **read-only** |
| setup | `modules/reading/setup/` | Service account, one library per folder, an auth key for the hub |
| hub | `modules/reading/hub/`, `hub/src/core/reading.ts` | Panel, series page, reader, page-image proxy (`Reader/image`, `file-dimensions`, `next-chapter`). Kavita's key stays on the server |
| progress | numbered hub migration | Kept per person in the hub's database: one Kavita account can't keep people apart |
| backups | `[backup]` (T-042) | Kavita's database and the hub's progress |

## Private, and easy to turn off
- **Off by default.** An install without `[modules.reading]` never downloads Kavita.
- **Who sees it:** one person (owner, 2026-12-24: "only having one owner who has access"). `owner = "<Jellyfin user name>"` names them and must be set before the module starts. For anyone else, other admins included, the pages answer 404, the dock item is missing, and nothing shows on Home. `visible_to = "everyone"` opens it up; the default is `"owner"`.
- **No address of its own:** Kavita listens on `127.0.0.1` only, so it can't be opened around the hub from the home network. `publish = true` is there for phone reader apps, off by default.
- **Homepage and Kuma don't list it** unless `visible_to = "everyone"`. Someone with a login on the server itself can still see that it runs and read its files; this hides it from people using the hub and the home network.
- **Hide switch in `/admin`:** hides it for everyone at once. `enabled = false` and `corner up` also stops and removes the container; once T-027's bridge exists the switch does both.
- Turning it off **deletes nothing**: files and reading progress are there if it's turned on again.

## Where files come from
Through the `media` share (D-026), and from the optional fetcher if it's turned on.

## T-044: optional fetcher (D-033)
Follows a series and downloads new chapters by itself, much as Sonarr does for shows.
- A **separate module** with its own switch, off by default. `reading` works fully without it, and turning it off never touches the library.
- Kept **outside this repo** and loaded with `[site] module_paths`. This public repo carries no source lists and no extension addresses; the install's owner picks the sources.
- Based on Suwayomi (see the table above). It saves CBZ files into the reading folders, which Kavita then picks up.
- As private as `reading`: same `owner` setting, no address of its own on the home network.
- **To prove first, before building the rest:** its file names and series details come through properly in Kavita, and its memory use on brook (9.7 GB in total) beside everything else.

## Order
1. **T-034 A:** Kavita, setup, settings, visibility, on/off.
2. **T-034 B:** Reading panel, series page, search.
3. **T-043:** the reader, manhwa strip first, then paged manga, then Home.
4. **T-044:** the fetcher, last.

## Checks
- **Security:** page images go through the hub with a session and the visibility check; ids are numbers only; archives are opened by Kavita, never by the hub.
- **Platforms:** brook's i3 is untested with Kavita: first scan time and memory are measured in T-034 A before the reader starts.
- **Effect on existing users:** none unless turned on. Clarence isn't touched.

## Risks
- **Kavita's API changes between versions:** pinned, called from one file, checked in CI against the real container.
- **Very tall manhwa pages** can exhaust a phone's memory: only pages near the screen are kept loaded.

## Verification plan
- **Unit:** direction and strip guess, progress, visibility.
- **CI:** real Kavita with a small generated test CBZ: set up from nothing, read a page through the hub, save progress, 404 for another admin and for a non-admin, nothing left running when off.
- **Owner on brook:** one manga and one manhwa, on phone and desktop; stop on one and continue on the other; turn it off and look for any trace.

## Rollback
`enabled = false`, `corner up`. Files stay.

## Out of scope
Reading offline, translation, sharing outside the household, paid Kavita+ features.
