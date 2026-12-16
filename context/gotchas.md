# Gotchas

Traps hit once, written down so they aren't hit twice: build quirks, API surprises, tool behaviour, things that look right but aren't. The assistant adds an entry whenever something cost more than about 15 minutes, or would have caused a wrong "it works" claim.

Format: **symptom** → cause → fix or how to avoid. Add the date and versions where relevant.

---

- **CI Docker job fails before building with `429 Too Many Requests` from auth.docker.io** (2026-12-16, GitHub-hosted runner) → shared runner IPs hit Docker Hub's anonymous pull limit; `setup-buildx-action` pulls `moby/buildkit` from Docker Hub → don't use setup-buildx (the runner's built-in builder is enough) and pull base images from `public.ecr.aws/docker/library/…` in CI (`NODE_IMAGE` build arg).
- **Podman on the Fedora laptop: container gets `EACCES` reading a bind mount** (2026-12-16, Podman 6.2.1) → SELinux labels → mount with `:z` (`scripts/ci-image-check.sh` does it for podman). Podman also drops `HEALTHCHECK` unless built with `--format docker`.

<!-- Example:
- **Tests pass locally but fail in CI with a timezone mismatch** (2026-11-20, Node 24) → the local machine runs SAST, CI runs UTC → set `TZ=UTC` in the test script so both agree.
-->
