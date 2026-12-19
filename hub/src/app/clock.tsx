"use client";
/** The time and date in the top bar, in the viewer's own locale and time zone. */
import { useEffect, useState } from "react";

export function Clock() {
  const [now, setNow] = useState<Date | null>(null);
  useEffect(() => {
    setNow(new Date());
    const timer = setInterval(() => setNow(new Date()), 15_000);
    return () => clearInterval(timer);
  }, []);
  // Rendered only in the browser, so the server's time zone never shows.
  if (!now) return <span className="clock" aria-hidden="true" />;
  return (
    <span className="clock" data-testid="clock">
      <time dateTime={now.toISOString()}>{now.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</time>
      <span className="clock-date">{now.toLocaleDateString([], { weekday: "short", day: "numeric", month: "short" })}</span>
    </span>
  );
}
