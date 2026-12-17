"use client";
/**
 * A plugin's panel (D-019): a sandboxed frame on /m/<id><path>. The page in it
 * may ask for a height with postMessage({type: "corner:resize", height}); only
 * messages from this frame's own window count, and the height is capped.
 */
import { useEffect, useRef, useState } from "react";
import { SANDBOX, clampHeight, isResizeFrom } from "../core/frame-message";

export function PluginFrame({ src, title }: { src: string; title: string }) {
  const ref = useRef<HTMLIFrameElement>(null);
  const [height, setHeight] = useState(160);
  useEffect(() => {
    function onMessage(event: MessageEvent) {
      const height = isResizeFrom(event, ref.current?.contentWindow ?? null);
      if (height !== null) setHeight(clampHeight(height));
    }
    window.addEventListener("message", onMessage);
    return () => window.removeEventListener("message", onMessage);
  }, []);
  return (
    <iframe
      ref={ref}
      className="plugin-frame"
      src={src}
      title={title}
      sandbox={SANDBOX}
      loading="lazy"
      style={{ height }}
      data-testid="plugin-frame"
    />
  );
}
