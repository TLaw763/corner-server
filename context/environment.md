# Environment (machine facts)

Facts the assistant needs to build, test and run things on each machine. **No secrets.** Note *where* a secret lives, never its value.

---

## Machine: `fedora` (owner's MacBook, development)

| Item | Value | Checked |
|---|---|---|
| OS and version | Fedora Linux 45 Workstation | 2026-12-13 |
| Git / GitHub CLI + signed-in account | git 2.56.1, gh signed in as `TLaw763`; repo identity TLaw763 + GitHub noreply email (set per repo) | 2026-12-13 |
| Language runtime(s) + version | Node v22.23.4, Python 3.15.2 | 2026-12-13 |
| Package manager | pnpm 10.34.10 (user-local in `~/.local`), npm 10.9.9 | 2026-12-13 |
| Containers | Podman 6.2.1 only: no Docker, no compose provider (see global lessons) | 2026-12-13 |
| Assistant tool + version | Claude Code 2.1.346 | 2026-12-13 |
| Where secrets live | none yet; installs keep secrets in their own `.env` (never in the repo) | 2026-12-13 |

## Machine: `imac-server` (development, from 2026-12-24)

| Item | Value | Checked |
|---|---|---|
| Use | Development only, as user `dev`, in `~/code/corner-server`. Never an install of corner-server: other things run on this machine | 2026-12-24 |
| Tools | Node v24.22.2 (CI uses 22), Python 3.11.2, git, gh signed in as `TLaw763` | 2026-12-24 |
| Local ports | The firewall refuses `dev` on most loopback ports, on purpose. 3150, 3151 and 8199 work. Hub smoke test: `SMOKE_PORT=3150 SMOKE_JF_PORT=3151 bash scripts/ci-hub-smoke.sh`; plugin proxy: the same plus `PLUGIN_PORT=8199 PLUGIN_RUNNER=python`. One at a time: they share ports | 2026-12-24 |
| Containers | None for `dev`: Docker is installed but not for this user, no Podman. Checks that need containers run in CI | 2026-12-24 |
| Access to brook | `ssh brook` (user `enigmic`, key `~/.ssh/id_ed25519_brook`), at home and over Tailscale; the owner confirmed its host key and added ours. sudo stays with the owner (R-006) | 2026-12-25 |

## Machine: `brook` (owner's own install, first real install: D-011, D-014)

| Item | Value | Checked |
|---|---|---|
| Hardware | iMac11,2 (21.5" mid-2010), Core i3 (4 threads), 9.7 GB RAM, Crucial MX300 525 GB SSD (replaced Apple drive), Radeon HD 4670, Intel P55 LPC at 00:1f.0 | 2026-12-16 |
| Network | Wi-Fi `wls1` (Atheros AR928X, ath9k), 192.168.10.123 by DHCP; Ethernet `enp2s0` unused (no cable yet) | 2026-12-16 |
| Fans | ODD ~1000, HDD ~1100, CPU ~1200 RPM at idle: no full-speed drive fan, unlike Clarence | 2026-12-16 |
| OS | Debian 13 (trixie), kernel 6.12.122, headless (SSH + standard utilities) | 2026-12-16 |
| Access | `ssh brook` (user `enigmic`): key `~/.ssh/id_ed25519_brook` on fedora, `~/.ssh/id_ed25519` on the Zorin laptop (alias `brook` → `brook.local`, added 2026-12-17); sudo needs the owner's password (R-006) | 2026-12-17 |

## Machine: `clarence` (Clarence's owner's server, live; reference + future install)

| Item | Value | Checked |
|---|---|---|
| Hardware | 2011 21.5" iMac, Core i5 (no AVX2), 16 GB RAM, SSD + 2 TB USB HDD `monocle` | 2026-12-13 |
| OS | Debian 13 (trixie) | 2026-12-13 |
| Containers | Docker 29.10.1, Compose v5.8.1; no Node on the host (hub builds in Docker) | 2026-12-13 |
| Access | `ssh clarence` (key-based, user `media-admin`); sudo needs the owner's password | 2026-12-13 |
| Live stack | compose project `entertainment` in `/srv/apps/entertainment/` (12 containers); repo `~/media-imac`, local commits only | 2026-12-13 |
| Hub | Next.js 16.5.1, React 19.3.1, TypeScript 5, SQLite via `node:sqlite` | 2026-12-13 |

Rules: Clarence belongs to its owner. Read-only unless the owner of this project and Clarence's owner agree to a change.

## Commands

| What | Command | Notes |
|---|---|---|
| Install | _not yet_ | set in Phase 0 |
| Run locally | _not yet_ | |
| Install deps | `npm install` (repo root, npm workspace) | Node 22 |
| Build hub | `npm -w hub run build` | then `npm -w hub run typecheck`, `npm -w hub test`, `bash scripts/ci-hub-smoke.sh` |
| Hub image | `podman build --format docker -f hub/Dockerfile -t localhost/corner-hub:local .` then `CONTAINER=podman bash scripts/ci-image-check.sh localhost/corner-hub:local` | Podman needs `:z` mounts (SELinux; the script does it) |
| Render examples | `bash scripts/ci-render-examples.sh` | needs Docker Compose ≥ 2.20: CI only on `fedora` (Podman, no compose) |
| Test | `python3 -m unittest discover -s cli/tests -t cli` | from the repo root; no deps |
| Lint / typecheck | _not yet_ | |

## Deployments and outside services
- GitHub: private repo under `TLaw763` (to be created, D-008).
- No cloud services. Remote access per install is Tailscale, logged in with that install owner's own account.

## Other machines
- Owner's own install: machine not chosen (D-011). Not `imac-home-server` (Enigmic production) unless decided.
