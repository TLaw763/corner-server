import path from "node:path";
import type { NextConfig } from "next";

// The repo root is the npm workspace root: built-in module hub code lives in
// modules/<id>/hub (ADR-0003 §1), outside this folder, and resolves its
// dependencies from the root node_modules. Turbopack and output tracing must
// both use that root, or those files are not resolved or not shipped.
const repoRoot = path.join(__dirname, "..");

const nextConfig: NextConfig = {
  output: "standalone",
  poweredByHeader: false,
  // Plugin pages (/m/<id>/…, D-019) use relative links, so their trailing
  // slash must reach the plugin as sent; Next would otherwise redirect it away.
  skipTrailingSlashRedirect: true,
  turbopack: { root: repoRoot },
  outputFileTracingRoot: repoRoot,
};

export default nextConfig;
