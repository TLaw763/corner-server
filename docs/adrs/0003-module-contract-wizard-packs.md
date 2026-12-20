# ADR-0003: Module contract, setup wizard (with network scan) and packs

- **Status:** Accepted 2026-12-16 (amended: root steps go through the owner, D-018; hardware profile renamed `imac`; `[hub] mode` for installable service modules, D-019; 2026-12-17: `[storage] media` and `kind = "core"`, T-020/T-021; 2026-12-19: root steps only at install, D-022)
- **Date:** 2026-12-13
- **Decision register:** D-001, D-015, D-016, D-017 · Tracker: T-003, T-009, T-010
- **Decided by:** owner, 2026-12-16: "Approve" after a 10-point walkthrough

## Context
corner-server is a core plus modules (ADR-0001). The owner asked for:
- a **setup wizard** that asks each module's questions (D-016), with a **terminal version** ("the terminal version is perfect");
- a **network scan** that pre-fills the wizard with suggested defaults ("can we have it do a network scan and pre fill the questions with the default setup suggestions", 2026-12-13, D-017);
- a **storefront** of shareable packs: themes, device setups, configs. Private now, public later (D-015).

All three depend on one thing: how a module describes itself and its settings. Getting that format right is the expensive part; everything else builds on it.

Inputs: `docs/inventory.md` (features, household values, hand-made app config), R-004 (Clarence's owner is not a developer: one button or one command).

## Decision (summary)
1. Every module is a folder with a **`module.toml`** that declares its services, dependencies, settings (as a schema), device detection rules, setup steps, hub parts, DB migrations and host units.
2. The **settings schema** drives the hub wizard, `corner setup` in a terminal, validation, and which values a pack may contain.
3. **`corner scan`** looks at the local network, matches what it finds against each module's `[[detect]]` rules and returns **suggestions** (modules to turn on and pre-filled answers). Nothing is applied until the user confirms.
4. **Packs** are pre-filled answers plus assets, described by `pack.toml`. They can never contain secrets, addresses or other per-home values. The validator enforces this, so moving the catalog to a public repo later needs no format change.
5. The hub talks to the host only through a **host bridge**: a fixed list of actions (`scan`, `apply`, `update`, `rollback`, `reconnect`), run by `corner` on the host without root. Steps that need root are shown as one command for the owner to run (D-018).

## 1. `module.toml`

```toml
id = "tv-samsung"
name = "Samsung TV control"
version = "1.0.0"
kind = "module"                 # module | hardware
core = ">=1.0 <2.0"             # core versions it works with
summary = "Turn the TV on, switch HDMI inputs and redirect remote buttons from the hub."
requires = []                   # other module ids
optional = ["launcher-android-tv"]
provides = ["tv-control"]       # capabilities others can require instead of a module id
conflicts = []

[compose]
file = "compose.yml"            # every service in it has profiles: ["tv-samsung"]
ports = []                      # declared so `corner` can catch clashes before starting

[[settings]]                    # see section 2
key = "tv.host"
type = "host"
label = "TV address"
help = "Found by the network scan. Change it only if the scan picked the wrong TV."
required = true
step = "Your TV"

[[detect]]                      # see section 3
id = "samsung-tizen"
method = "http"
port = 8001
path = "/api/v2/"
match = { "device.OS" = "Tizen" }
fills = { "tv.host" = "{address}", "tv.model" = "{json:device.modelName}", "tv.name" = "{json:device.name}" }
suggest_module = true

[[setup]]                       # idempotent steps, run in order by `corner apply`
id = "pair"
run = "setup/10_pair.py"
interactive = "Accept the prompt on the TV within 30 seconds."
# Added 2026-12-20 (T-025): before_start = true runs a step before the
# containers start (files an app must find on its first start); uses = ["series"]
# gives a step those modules' secrets, only for modules in requires or optional.

[hub]
entry = "hub/index.ts"          # panels, home sections, admin page, API handlers, workers
api_aliases = ["/api/tv/status", "/api/tv/action", "/api/tv/launcher", "/api/tv/relay"]

[db]
migrations = "migrations/"      # 0001_baseline.sql, 0002_….sql; owns tables tv_config

[host]
units = ["units/reconnect.path", "units/reconnect.service"]

[storage]                       # amended 2026-12-17 (T-021)
media = ["tv", "downloads/tv"]  # folders under the install's [core] media_dir; corner up makes them
```

Rules:
- `requires` and `provides` are resolved before anything runs; a missing or conflicting module stops `corner apply` with a plain message.
- Hardware profiles (`imac`, covering iMac11,x/12,x) use the same file with `kind = "hardware"`, no hub part needed.
- A module's tables, settings keys and API paths are namespaced by its id, except the **aliases** Clarence's devices already call (D-010), declared in `api_aliases`.
- **Hub part, two modes (D-019):**
  - `mode = "builtin"` (default): `entry` is TypeScript compiled into the hub image. For modules ported from Clarence and core features; may use `api_aliases` and the hub DB (`[db]`).
  - `mode = "service"`: the module ships no hub code. Its own container serves its UI and API; the hub proxies `/api/m/<id>/…` to `url` and shows each panel in a frame, passing the hub's theme tokens. `api_aliases` and `[db]` are not allowed (the module keeps its own data in its container volume). Such a module can be installed at runtime (`corner module install`, or the hub Store) into the install's `modules/` folder, with no hub rebuild.

    ```toml
    [hub]
    mode = "service"
    url = "http://weather-web:8080"   # inside the compose network: one of its compose.yml services; port may be "{setting.key}"
    panels = [{ id = "main", title = "Weather", path = "/panel" }]
    ```
- **Media folders (amended 2026-12-17, T-021):** `[storage] media` lists folders, relative to the install's media folder (`[core] media_dir`), that the module needs; `corner up` creates them as the install's user before starting. Plain names joined by `/`, no `.` or `..`. Downloads and library folders should share one filesystem so downloads are hardlinked, not copied; `corner doctor` warns when they don't.
- **The core (amended 2026-12-17, T-020):** `core/module.toml` uses the same contract with `kind = "core"`; it is always on and answers its settings in `site.toml` `[core]`.
- **Migrations:** numbered SQL per module, tracked in `corner_migrations(module, number, applied_at)`. Migration `0001_baseline` of each module matches Clarence's current tables, so Clarence starts already at baseline.

## 2. Settings schema (drives the wizard)

Each `[[settings]]` entry:

| Field | Meaning |
|---|---|
| `key` | dotted name, stored under the module in `site.toml` (`[modules.tv-samsung] tv.host = …`) |
| `type` | `string`, `int`, `bool`, `enum`, `list`, `map`, `path`, `drive`, `host`, `port`, `secret` |
| `label`, `help` | plain words for a non-developer |
| `default` | used when nothing is detected or packed |
| `required`, `validate` | `min`/`max`/`pattern`/`choices`; checked in the hub, in the terminal and by `corner apply` |
| `step` | wizard page the question appears on |
| `when` | show only if another answer matches (e.g. PS3 direct link only if `ps3.connection = "direct"`) |
| `scope` | `site` (default) or `secret`: secrets go to `.env`, never `site.toml`, never a pack |
| `advanced` | hidden unless "Show advanced" |

**Where an answer comes from, in priority order:** the existing install (`corner adopt` for Clarence), the network scan, a chosen pack, the module default. The wizard shows where each pre-filled value came from ("found on your network", "from pack *Living room: Samsung + Android box*").

**Wizard flow (hub, first run):** welcome → network scan (can skip) → suggested modules, ticked on from the scan → optional starting pack → one page per `step` → review → Apply (progress per setup step; a step that needs the user, like accepting the TV pairing prompt, shows its `interactive` text and waits).

**Terminal (`corner setup`):** same schema, same order, same validation; pre-filled values in brackets, Enter accepts. Works over SSH with no hub running, so it is also the recovery path.

**After setup:** turning on a module in the hub admin runs the same flow for that module only. Re-running the wizard shows current values and only applies what changed.

## 3. Network scan (`corner scan`, D-017)

Runs on the host (it needs the host network; the hub container doesn't have it) through the host bridge, or directly in a terminal. Python standard library only.

**What it does:**
1. Finds the host's own LAN subnets from its interfaces. **Only private ranges, only directly attached subnets, at most a /23 each.** Never scans beyond them.
2. Passive first: the neighbour table (`/proc/net/arp`, `ip neigh`) and mDNS/DNS-SD (`avahi-browse` when present).
3. Active, gentle: one SSDP M-SEARCH; then TCP connects only to the ports that `[[detect]]` rules ask for, rate-limited, total time capped (about 30 s).
4. Matches results against every module's `[[detect]]` rules (also for modules not yet on).

**Detect methods:** `mdns` (service type, TXT match), `ssdp` (ST/USN/server match), `http` (port + path + JSON or header match), `tcp` (port open, optional banner), `mac-vendor` (OUI prefix list shipped with the module, e.g. Nintendo, Sony). A rule can combine methods; each hit has a confidence (high = protocol answered with a matching identity, low = only a port or vendor).

**Output:** JSON with devices (address, MAC vendor, what matched), suggested modules, and pre-filled settings with their source and confidence. Example suggestions from Clarence's network: Samsung TV (Tizen API on 8001) → `tv-samsung` with host and model; Android box with ADB on 5555 → `launcher-android-tv`; PS3 with webMAN (HTTP + FTP) → `games-ps3`; Jellyfin/Plex already on the LAN → a warning.

**Rules:**
- Suggestions only. Nothing is turned on until the user confirms in the wizard or terminal.
- Scan results are not stored beyond the wizard session, except values the user accepts (which land in `site.toml` like any answer).
- Addresses found by DHCP can change. When a found device has a MAC, the wizard suggests a DHCP reservation and the module may store the MAC so reconnect logic (Clarence's `reconnect-tv.py`) can find it again.
- The scan can be skipped; every question still works by hand.

## 4. Packs and the storefront (D-015)

```toml
# pack.toml
id = "living-room-samsung-android"
kind = "device-setup"            # theme | device-setup | app-preset | launcher-layout
name = "Living room: Samsung TV + Android TV box + Wii + PS3"
version = "1.0.0"
core = ">=1.0 <2.0"
author = "…"
summary = "…"
preview = "preview.webp"
modules = ["tv-samsung", "launcher-android-tv", "games-wii", "games-ps3"]

[settings."tv-samsung"]
"inputs" = { box = 1, wii = 2, ps3 = 3 }
"redirect.www" = "jellyfin"
```

| Kind | Contains |
|---|---|
| `theme` | hub design tokens (colours, radii, font), backdrop layers, moods; the Jellyfin theme is generated from it |
| `device-setup` | which modules + their non-secret settings (HDMI map, button redirects, console choices) |
| `app-preset` | settings for one module's app config (quality, anime audio profiles, seeding limits, region policy, public indexer list) |
| `launcher-layout` | Android TV ribbon order and tiles |

**What a pack may not contain (enforced by `corner pack check`):** any setting whose type is `secret` or `host`, any `scope = "secret"` key, MAC addresses, tokens, private indexer details, file paths outside the pack, or household names (the check rejects values matching the installing site's own name/hostname when exporting). Assets are size-limited and images only.

**Storefront, private for now:**
- Catalog = a separate private repo `TLaw763/corner-packs` with one folder per pack and an `index.json` built by CI (`corner pack check` on every PR).
- The hub admin **Store** page lists packs from the index (preview, what it changes, which modules it needs), installs one as a starting point, and lets the user change it. **Export** turns the current setup into a new pack (secrets and addresses stripped automatically) for sharing.
- Installs read the catalog with the same read-only token they already use for updates (D-002).
- **Going public later** = make that repo public (or a public copy) and keep the same checks. No pack format change (D-015).

## 5. Host bridge
- Hub writes a request (`{action, args, id}`) into a bridge folder in the install's data folder; a systemd path unit runs `corner bridge`, which accepts only `scan`, `apply`, `update`, `rollback`, `reconnect`, validates arguments against the schema, and writes progress and the result back for the hub to show.
- Same pattern Clarence already uses for TV reconnect, made generic. Runs as the install's service user, which needs no root: Docker (via the `docker` group), render, scan and app setup don't.
- **Root steps go through the owner (D-018, R-006).** No sudoers rule, no passwordless sudo. When an apply or update needs root (installing a host unit, mounting a drive), the bridge stops at that step and the hub (or `corner`) shows the one exact command to run, e.g. `sudo corner host-apply tv-samsung`; it then continues once the step reports done. `module.toml` marks such steps with `root = true` so the wizard can say up front that a command will be needed.
- **Amended 2026-12-19 (D-022):** root steps happen only in host setup and in host updates, never from the hub at runtime. Host setup installs every root piece a module may need, off by default; a module turns on only what a user-level service controls. The bridge itself is user-level only.

## Options considered
### A. Schema-driven modules, wizard and packs from one `module.toml` (chosen)
- Results in: one place per module for questions, defaults, detection and validation; wizard, terminal and packs can't drift apart.
### B. Hand-written wizard pages per module
- Results in: more freedom per page, but packs and the terminal version need separate code and drift.
### C. Scan inside the hub container with host networking
- Results in: simpler wiring, but the hub would need host network and more privileges. Rejected: the bridge keeps the hub unprivileged.

## Consequences
- **Enables:** low-friction installs (scan → confirm → apply); Clarence's migration as "confirm pre-filled answers"; shareable setups without leaking anything private.
- **Rules out:** modules that need hand-made app config with no API (those steps must be scripted or documented as an `interactive` step).
- **New work it creates:** schema validator (shared by CLI and hub), `corner scan`, `corner bridge`, `corner pack check/export`, Store page, wizard UI, catalog repo + CI.
- **Risks:** scans can be slow or noisy on odd networks → hard caps and skip button; a module's detect rule could misidentify a device → confidence shown and nothing applied without confirmation; pack check misses a new kind of private value → the check runs on export, on catalog PRs, and again before going public.

## Revisit when
A module can't express its setup in the schema, or the catalog goes public (re-check the pack rules first).
