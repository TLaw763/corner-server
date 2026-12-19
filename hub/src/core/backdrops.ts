/**
 * Backdrops (D-023, T-023 step 4): pictures behind the hub, shipped in the
 * image under /backdrops/<id>/<mood>.webp. A theme names one by id; nobody
 * uploads them (D-023). Each backdrop has moods, one picture per part of the
 * day, and each mood says whether the light or dark colours go with it.
 *
 * "canyon" is Clarence's panoramic canyon (media-imac, pre-rendered 1280x720
 * per mood). Clarence animates it; here each mood is a still picture.
 */
import type { Mode } from "./mode";

export interface Mood {
  id: string;
  /** Hours of the day it covers: from (inclusive) to (exclusive), 0–24; may wrap past midnight. */
  from: number;
  to: number;
  scheme: "light" | "dark";
}

export interface Backdrop {
  id: string;
  name: string;
  moods: Mood[];
  /** The mood for someone who picked Light, and for Dark. */
  light: string;
  dark: string;
}

export const BACKDROPS: Record<string, Backdrop> = {
  canyon: {
    id: "canyon",
    name: "Canyon (Clarence)",
    // Clarence's moodForHour, as hour ranges.
    moods: [
      { id: "morning", from: 5, to: 10, scheme: "light" },
      { id: "noon", from: 10, to: 15, scheme: "light" },
      { id: "golden", from: 15, to: 18, scheme: "light" },
      { id: "dusk", from: 18, to: 20, scheme: "light" },
      { id: "evening", from: 20, to: 21.5, scheme: "light" },
      { id: "night", from: 21.5, to: 5, scheme: "dark" },
    ],
    light: "morning",
    dark: "night",
  },
};

export function isBackdropId(id: unknown): id is string {
  return typeof id === "string" && Object.hasOwn(BACKDROPS, id);
}

export function backdropUrl(backdrop: Backdrop, mood: string): string {
  return `/backdrops/${backdrop.id}/${mood}.webp`;
}

function covers(m: Mood, hour: number): boolean {
  return m.from <= m.to ? hour >= m.from && hour < m.to : hour >= m.from || hour < m.to;
}

/** The mood for a time of day (hours, 0–24, with fractions). */
export function moodAt(backdrop: Backdrop, hour: number): Mood {
  return backdrop.moods.find((m) => covers(m, hour)) ?? backdrop.moods.find((m) => m.id === backdrop.light)!;
}

/** The mood to show: Light and Dark pick their own; Auto follows the clock, as on Clarence. */
export function moodFor(backdrop: Backdrop, mode: Mode, date: Date): Mood {
  if (mode !== "auto") {
    const id = mode === "light" ? backdrop.light : backdrop.dark;
    return backdrop.moods.find((m) => m.id === id)!;
  }
  return moodAt(backdrop, date.getHours() + date.getMinutes() / 60);
}
