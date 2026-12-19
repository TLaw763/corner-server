/** Server start hook (Next.js). The database setup is Node-only: instrumentation-node.ts (T-022). */
export async function register() {
  if (process.env.NEXT_RUNTIME === "nodejs") await import("./instrumentation-node");
}
