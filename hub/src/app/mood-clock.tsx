"use client";
/**
 * Keeps <html data-mood> on the backdrop's mood (T-023 step 4): every minute
 * in Auto, and right away when the person switches Light/Dark/Auto. The
 * server sets the first mood, so the page doesn't flash.
 */
import { useEffect } from "react";
import { BACKDROPS, moodFor } from "../core/backdrops";
import { MODE_EVENT, parseMode, type Mode } from "../core/mode";

export function MoodClock({ backdrop, initialMode }: { backdrop: string; initialMode: Mode }) {
  useEffect(() => {
    const b = BACKDROPS[backdrop];
    if (!b) return;
    let mode = initialMode;
    const apply = () => { document.documentElement.dataset.mood = moodFor(b, mode, new Date()).id; };
    const onMode = (e: Event) => { mode = parseMode((e as CustomEvent<string>).detail); apply(); };
    apply();
    const timer = window.setInterval(apply, 60_000);
    window.addEventListener(MODE_EVENT, onMode);
    return () => { window.clearInterval(timer); window.removeEventListener(MODE_EVENT, onMode); };
  }, [backdrop, initialMode]);
  return null;
}
