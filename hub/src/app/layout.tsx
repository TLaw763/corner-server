import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = { title: "corner hub" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <head>
        <link rel="stylesheet" href="/api/theme.css" />
      </head>
      <body>{children}</body>
    </html>
  );
}
