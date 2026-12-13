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
| Build | _not yet_ | |
| Test | _not yet_ | |
| Lint / typecheck | _not yet_ | |

## Deployments and outside services
- GitHub: private repo under `TLaw763` (to be created, D-008).
- No cloud services. Remote access per install is Tailscale, logged in with that install owner's own account.

## Other machines
- Owner's own install: machine not chosen (D-011). Not `imac-home-server` (Enigmic production) unless decided.
