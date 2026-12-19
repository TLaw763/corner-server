import { redirect } from "next/navigation";
import { wizardDone } from "../../core/jellyfin";
import { currentUser } from "../../core/session";
import { LoginForm } from "./form";

export const dynamic = "force-dynamic";

/** Only a path on this hub: never another site (open redirect). */
function safeNext(next: string | string[] | undefined): string {
  const value = Array.isArray(next) ? next[0] : next;
  return value && value.startsWith("/") && !value.startsWith("//") && !value.startsWith("/\\") ? value : "/";
}

export default async function Login({ searchParams }: { searchParams: Promise<{ next?: string | string[] }> }) {
  const next = safeNext((await searchParams).next);
  if (await currentUser()) redirect(next);
  const done = await wizardDone();
  return (
    <main className="login">
      <h1>Sign in</h1>
      <p className="muted">Use your Jellyfin username and password.</p>
      {done === false && (
        <div className="notice" data-testid="jellyfin-setup-needed">
          <p><strong>Jellyfin isn&apos;t set up yet.</strong> Open Jellyfin and finish its setup wizard first: the account you make there is the one you sign in with here.</p>
          <p className="muted">Jellyfin is on this server at port 8096, for example <code>http://brook.local:8096</code> (use your server&apos;s name).</p>
        </div>
      )}
      {done === null && (
        <div className="notice" data-testid="jellyfin-unreachable">
          <p>The hub can&apos;t reach Jellyfin right now, so signing in may fail. If it was just started, give it a minute.</p>
        </div>
      )}
      <LoginForm next={next} />
    </main>
  );
}
