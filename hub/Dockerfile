# Hub image (T-006, D-002). Build from the repo root, which is the npm
# workspace and holds the modules' hub code:
#   docker build -f hub/Dockerfile -t corner-hub .
# Runs as the unprivileged `node` user (an install sets its own user's id),
# reads /data/hub.json (HUB_CONFIG) and keeps its database in /state (HUB_STATE).
# Mount a folder that holds only hub.json at /data, never the install's data
# folder itself: that one also holds .env with every secret. (A single-file
# bind mount would miss updates: `corner render` replaces the file.)
#
# NODE_IMAGE: CI uses the same official image from AWS's public mirror
# (public.ecr.aws/docker/library/node:22-slim) to avoid Docker Hub rate limits.
ARG NODE_IMAGE=node:22-slim

FROM ${NODE_IMAGE} AS deps
WORKDIR /repo
COPY package.json package-lock.json .npmrc ./
COPY hub/package.json hub/
# hub/node_modules holds only version clashes; make sure it exists for the COPY below.
RUN npm ci --workspace hub --include-workspace-root && mkdir -p hub/node_modules

FROM ${NODE_IMAGE} AS builder
WORKDIR /repo
ENV NEXT_TELEMETRY_DISABLED=1
COPY --from=deps /repo/node_modules ./node_modules
COPY --from=deps /repo/hub/node_modules ./hub/node_modules
# Only what the hub build reads: the app, and module folders (their hub/ code).
COPY package.json package-lock.json VERSION ./
COPY hub ./hub
COPY modules ./modules
COPY hardware ./hardware
COPY sites/examples/modules ./sites/examples/modules
RUN npm -w hub run build

FROM ${NODE_IMAGE} AS runner
ARG VERSION=dev
LABEL org.opencontainers.image.source="https://github.com/TLaw763/corner-server" \
      org.opencontainers.image.title="corner-hub" \
      org.opencontainers.image.description="corner-server hub" \
      org.opencontainers.image.version="${VERSION}"
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3080 \
    HOSTNAME=0.0.0.0 \
    HUB_CONFIG=/data/hub.json \
    HUB_STATE=/state \
    CORNER_IMAGE_VERSION=${VERSION}
# Standalone output keeps the repo layout: server at hub/server.js. The code
# stays root-owned so the server process can't change it; only Next's cache
# folder is writable.
COPY --from=builder /repo/hub/.next/standalone ./
COPY --from=builder /repo/hub/.next/static ./hub/.next/static
# /state: the hub's database (T-022); an install mounts its apps/hub folder there.
RUN mkdir -p /data /state hub/.next/cache && chown node:node hub/.next/cache /state
USER node
EXPOSE 3080
# 200 with a hub.json, 503 without one: both mean the server is up.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD ["node", "-e", "fetch('http://127.0.0.1:3080/api/health').then(r=>process.exit(r.status<500||r.status===503?0:1)).catch(()=>process.exit(1))"]
CMD ["node", "hub/server.js"]
