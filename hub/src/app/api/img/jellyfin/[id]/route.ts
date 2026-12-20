/**
 * GET /api/img/jellyfin/<id>[?type=Primary|Backdrop|Thumb&maxWidth=80…1280]
 * (T-024, Clarence's path): an item's picture from Jellyfin with the hub's
 * key, so browsers never talk to Jellyfin or see the key. Signed in only.
 */
import { hubState } from "../../../../../core/hub";
import { isJellyfinId, kindsOn, mediaEnv, MEDIA_TIMEOUT_MS } from "../../../../../core/media";
import { unauthorized, userFromRequest } from "../../../../../core/session";

export const dynamic = "force-dynamic";

const TYPES = new Set(["Primary", "Backdrop", "Thumb"]);
const IMAGE_TYPES = /^image\/(jpeg|png|webp|gif|avif)$/;
const MAX_BYTES = 10 * 1024 * 1024;

const plain = (status: number, text: string) =>
  new Response(text, { status, headers: { "content-type": "text/plain; charset=utf-8", "cache-control": "no-store" } });

export async function GET(request: Request, { params }: { params: Promise<{ id: string }> }) {
  if (!userFromRequest(request)) return unauthorized();
  // Only for an install that shows media: not a general Jellyfin fetcher.
  const state = hubState();
  if (!state.ok || kindsOn(state.config.modules.map((m) => m.id)).length === 0) return plain(404, "Not found");
  const { id } = await params;
  if (!isJellyfinId(id)) return plain(400, "Bad id");
  const url = new URL(request.url);
  const typeParam = url.searchParams.get("type") ?? "Primary";
  const type = TYPES.has(typeParam) ? typeParam : "Primary";
  const width = Math.min(1280, Math.max(80, Number.parseInt(url.searchParams.get("maxWidth") ?? "480", 10) || 480));
  const { jellyfin, fetchImpl } = mediaEnv();
  if (!jellyfin.key) return plain(503, "No Jellyfin key");
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), MEDIA_TIMEOUT_MS);
  try {
    const res = await fetchImpl(`${jellyfin.base}/Items/${id}/Images/${type}?maxWidth=${width}&quality=85`, {
      headers: { authorization: `MediaBrowser Token="${jellyfin.key}"` },
      cache: "no-store",
      redirect: "manual",
      signal: controller.signal,
    });
    if (!res.ok) return plain(res.status === 404 ? 404 : 502, "Image unavailable");
    const contentType = (res.headers.get("content-type") ?? "").split(";")[0].trim().toLowerCase();
    if (!IMAGE_TYPES.test(contentType)) return plain(502, "Image unavailable");
    const body = await res.arrayBuffer();
    if (body.byteLength > MAX_BYTES) return plain(502, "Image too big");
    return new Response(body, {
      headers: {
        "content-type": contentType,
        "content-length": String(body.byteLength),
        "cache-control": "private, max-age=3600",
        "x-content-type-options": "nosniff",
      },
    });
  } catch {
    return plain(502, "Image unavailable");
  } finally {
    clearTimeout(timer);
  }
}
