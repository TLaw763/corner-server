/** The top bar every theme shares (D-023): site, clock, appearance, who's signed in. */
import { cookies } from "next/headers";
import { MODE_COOKIE, parseMode } from "../core/mode";
import type { User } from "../core/auth";
import { Clock } from "./clock";
import { ModeToggle } from "./mode-toggle";

export async function TopBar({ siteName, user }: { siteName: string; user: User }) {
  const mode = parseMode((await cookies()).get(MODE_COOKIE)?.value);
  const initial = siteName.trim().charAt(0).toUpperCase() || "C";
  return (
    <header className="topbar" data-testid="topbar">
      <div className="topbar-site">
        <span className="site-mark" aria-hidden="true">{initial}</span>
        <h1>{siteName}</h1>
      </div>
      <Clock />
      <div className="topbar-user">
        <ModeToggle initial={mode} />
        <span className="muted" data-testid="signed-in-as">{user.name}{user.isAdmin ? " (admin)" : ""}</span>
        <form method="post" action="/api/auth/logout">
          <button type="submit">Sign out</button>
        </form>
      </div>
    </header>
  );
}
