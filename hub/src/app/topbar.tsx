/** The top bar every theme shares (D-023): site, clock, appearance, who's signed in, Admin for admins. */
import { cookies } from "next/headers";
import { MODE_COOKIE, parseMode } from "../core/mode";
import type { User } from "../core/auth";
import { Clock } from "./clock";
import { ModeToggle } from "./mode-toggle";

export async function TopBar({ siteName, user, current }: { siteName: string; user: User; current?: "home" | "admin" }) {
  const mode = parseMode((await cookies()).get(MODE_COOKIE)?.value);
  const initial = siteName.trim().charAt(0).toUpperCase() || "C";
  return (
    <header className="topbar" data-testid="topbar">
      <div className="topbar-site">
        <span className="site-mark" aria-hidden="true">{initial}</span>
        <h1><a href="/" className="site-home" aria-current={current === "home" ? "page" : undefined}>{siteName}</a></h1>
      </div>
      <Clock />
      <div className="topbar-user">
        <ModeToggle initial={mode} />
        {user.isAdmin && (
          <a href="/admin" className="topbar-link" data-testid="admin-link" aria-current={current === "admin" ? "page" : undefined}>Admin</a>
        )}
        <span className="muted" data-testid="signed-in-as">{user.name}{user.isAdmin ? " (admin)" : ""}</span>
        <form method="post" action="/api/auth/logout">
          <button type="submit">Sign out</button>
        </form>
      </div>
    </header>
  );
}
