# 2026-12-20 (late): Seerr on brook, Home, rc.8

Moved from `context/SESSION-HANDOFF.md`; links are relative to that file.

### 2026-12-20 (late): brook on rc.7 + Seerr, Clarence's indexers, T-025 done, T-035 Home, rc.8 (fedora)

**Shipped**
- brook: install 06 steps 6–7 (Seerr ready, hub rc.7); Clarence's 7 public indexers in brook's `site.toml` (6 added; 1337x timed out). Old file: `/srv/corner/site.toml.bak-2026-12-20`.
- D-027 amended (hub checkbox picker later, T-036); D-031 accepted (Home: A).
- T-035 Home, #29 merged `f48b844`, tag `v0.1.0-rc.8`, release run 50672782472 green, image public (manifest 200); rc.8 on brook (owner: "yes, put rc.8 on brook and run corner up").
- brook read-only after rc.8: hub `corner-hub:0.1.0-rc.8` healthy; real Seerr's `GET /request?requestedBy=` lists the owner's 2 requests and none for an unknown user; EZTV reached Sonarr.

**Verified**
- brook (read-only): hub rc.7 healthy, `corner logins seerr --check` OK, `SEERR_API_KEY` present; both requests reached Radarr/Sonarr and download (Your Name. 1080p, Ted Lasso 22 episodes).
- #28 checklist on brook: steps 1, 2, 4 passed (owner: "Downloads view looks fine on desktop and phone"); T-025 done.
- #29: Vitest 237/237, Python 196 OK, smoke 182/182, plugin proxy OK, CI 5/5 on `d6325fb`; real Jellyfin 10.11.11 in Podman (Resume/NextUp/Latest shapes, built hub's Home filled); screenshots 1280/390 px in the clarence theme; `/code-review`: 5 findings, 4 fixed in `d6325fb` (movies-only Jellyfin errors, Seerr FAILED/COMPLETED, Downloading now problems, null panels only dropped on Home), 1 checked and unchanged (`requestedBy` is in Seerr v3.5.2's spec).

- brook fixes for T-037 (by hand, owner's go): manual library scan; Jellyfin and Homepage recreated (stale DNS); Movies/Shows `EnableInternetProviders` and `EnableRealtimeMonitor` on; owner finished Jellyfin's wizard. Verified: Your Name. TMDB 372058 and Ted Lasso TMDB 97546 with posters, 7 episodes named.

**Not verified**
- #29 checklist on brook (owner); #28 step 3 (no non-admin Jellyfin user on brook).

**Owner decisions**
- "yes, copy the files and run corner up"; "Add Clarence's indexers to brook now, and do the hub checkboxes later"; "yes, mark T-025 done and start the home view plan"; "approve the plan with downloads and requests on Home"; "merge it and tag rc.8"; "yes, put rc.8 on brook and run corner up"; "yes, run the library scan and add the tracker item"; "go ahead and recreate the stuff on brook"; "Yes, please proceed" (library options); Jellyfin wizard: "Done".
