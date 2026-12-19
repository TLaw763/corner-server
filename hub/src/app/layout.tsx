import type { Metadata } from "next";
import { cookies } from "next/headers";
import { BACKDROPS, moodFor } from "../core/backdrops";
import { getDb } from "../core/db";
import { MODE_COOKIE, parseMode } from "../core/mode";
import { defaultTheme, type Theme } from "../core/theme";
import { activeTheme } from "../core/theme-store";
import "./globals.css";
import { MoodClock } from "./mood-clock";

export const metadata: Metadata = { title: "corner hub" };

function installTheme(): Theme {
  try {
    return activeTheme(getDb());
  } catch {
    return defaultTheme(); // theme.css falls back the same way
  }
}

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  // Each person's light/dark/auto choice, applied before the first paint (D-023).
  const mode = parseMode((await cookies()).get(MODE_COOKIE)?.value);
  // A theme with a backdrop: its mood for now (the server's clock, the install's time zone), so the first paint is right.
  const backdrop = installTheme().backdrop;
  const mood = backdrop && BACKDROPS[backdrop] ? moodFor(BACKDROPS[backdrop], mode, new Date()).id : undefined;
  return (
    <html lang="en" data-mode={mode === "auto" ? undefined : mode} data-backdrop={mood ? backdrop : undefined} data-mood={mood}>
      <head>
        <link rel="stylesheet" href="/api/theme.css" />
      </head>
      <body>
        {children}
        {mood && backdrop && <MoodClock backdrop={backdrop} initialMode={mode} />}
      </body>
    </html>
  );
}
