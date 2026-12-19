# Releases (T-006, D-002, D-013)

A release is a git tag. CI builds the hub image for it into the private GitHub registry, then pulls it back and checks it runs. Installs update only when someone presses Update (D-013; the button comes later).

## Make a release

1. On `main`, set `VERSION` (core version, e.g. `0.1.0`) in a PR and merge it.
2. Tag and push, on the laptop in the repo folder:
   ```bash
   git switch main && git pull --ff-only
   git tag -a v0.1.0 -m "corner-server 0.1.0"
   git push origin v0.1.0
   ```
   A pre-release (a test) uses a suffix: `v0.1.0-rc.1`.
3. Watch it: `gh run list -R TLaw763/corner-server --workflow Release -L 1`. Both jobs green = done.

The tag must be `v` + `VERSION`, optionally with `-<suffix>`, on a commit that is on `main`; anything else fails the first step. `latest` and `x.y` only move forward: re-releasing an older version doesn't move them back. The first tag of all, and every final release, needs the owner's OK (AGENTS.md §5).

## What it produces

| Tag pushed | Image tags (`ghcr.io/tlaw763/corner-hub`) |
|---|---|
| `v0.1.0` | `0.1.0`, `0.1`, `latest` |
| `v0.1.0-rc.1` | `0.1.0-rc.1` only (never `latest`) |

- Mount at `/data` a folder that holds **only `hub.json`**, never the install's data folder: that one also has `.env` with every secret. A single-file mount would miss updates, since `corner render` replaces the file. The core's compose file does this: `corner render` writes `hub/hub.json` and the hub mounts `hub/` read-only (T-017, T-020).
- Image: `node:22-slim` (CI pulls it from the official AWS mirror, `public.ecr.aws/docker/library`, to avoid Docker Hub rate limits) + the Next.js standalone server, about 280 MB, `linux/amd64`. Runs as user `node` (the code is root-owned, read-only to it), listens on 3080, reads `/data/hub.json` (`HUB_CONFIG`). Has a Docker healthcheck on `/api/health`.
- The package is **public** (D-021), and so is the code repo (D-008, since 2026-12-19). A package's visibility is set on the package itself, not inherited from the repo. It is linked to the repo by its `org.opencontainers.image.source` label. No licence: all rights reserved. A public package can't be made private again (only deleted and republished under a new name), so never put secrets or household details in the image.
- Checked by `.github/workflows/release.yml` → `scripts/ci-image-check.sh`: pulls by digest, runs it against the example site, checks panel, API, non-root user and version label.
- PRs that change the image build run the same build and check without pushing (`.github/workflows/image.yml`).

## Pulling on an install

The image is public (D-021), so installs pull it without a login or token. The hub tag comes from the checkout's `VERSION`, or `[core] hub_tag` to pin another (e.g. an rc).

## Build it locally

```bash
docker build -f hub/Dockerfile --build-arg VERSION=0.1.0-local -t corner-hub:local .
# Fedora laptop (Podman): add --format docker to keep the healthcheck
CONTAINER=podman bash scripts/ci-image-check.sh localhost/corner-hub:local 0.1.0-local
```
