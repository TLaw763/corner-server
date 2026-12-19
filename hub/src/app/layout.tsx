import type { Metadata } from "next";
import { cookies } from "next/headers";
import { MODE_COOKIE, parseMode } from "../core/mode";
import "./globals.css";

export const metadata: Metadata = { title: "corner hub" };

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  // Each person's light/dark/auto choice, applied before the first paint (D-023).
  const mode = parseMode((await cookies()).get(MODE_COOKIE)?.value);
  return (
    <html lang="en" data-mode={mode === "auto" ? undefined : mode}>
      <head>
        <link rel="stylesheet" href="/api/theme.css" />
      </head>
      <body>{children}</body>
    </html>
  );
}
