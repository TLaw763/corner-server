// Next's standalone output leaves out public/ (backdrop pictures, T-023) and
// .next/static (CSS and JS chunks). Copy both next to the standalone server,
// as Next's docs say, so a local run and the smoke test serve the same files
// as the image (whose Dockerfile also copies .next/static).
import { cpSync, existsSync } from "node:fs";

const root = ".next/standalone/hub";
if (!existsSync(root)) {
  console.error(`copy-standalone-assets: no ${root} (is output: "standalone" still set?)`);
  process.exit(1);
}
cpSync("public", `${root}/public`, { recursive: true });
cpSync(".next/static", `${root}/.next/static`, { recursive: true });
console.log(`copy-standalone-assets: public/ and .next/static → ${root}`);
