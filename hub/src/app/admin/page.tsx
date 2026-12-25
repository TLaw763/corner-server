/**
 * /admin (T-023 step 2): for Jellyfin admins only. Which core and hub image
 * this is, the server's name, its backups (T-042), every module with its state
 * (step 2), the download apps' sign-in (T-046), and the install's themes (step 3). Updates come with T-027.
 */
import { notFound, redirect } from "next/navigation";
import { adminView, imageVersion, STATE_LABELS } from "../../core/admin";
import { loadBackups } from "../../core/backups";
import { hubState } from "../../core/hub";
import { currentUser } from "../../core/session";
import { MIN_PASSWORD, signInApps } from "../../core/sign-in";
import { getDb } from "../../core/db";
import { activeThemeId, listThemes } from "../../core/theme-store";
import { registry } from "../../generated/registry";
import { TopBar } from "../topbar";
import { SignIn } from "./sign-in";
import { Themes } from "./themes";

export const dynamic = "force-dynamic";

export default async function Admin() {
  const user = await currentUser();
  if (!user) redirect("/login?next=/admin");
  // Not an admin: the page doesn't exist for them.
  if (!user.isAdmin) notFound();
  const state = hubState();
  const image = imageVersion();
  if (!state.ok) {
    return (
      <div className="shell">
        <TopBar siteName="corner hub" user={user} current="admin" />
        <main className="deck admin" data-testid="admin">
          <h2>Admin</h2>
          <div className="notice" data-testid="setup-needed">
            <p><strong>This hub has no setup yet.</strong> {state.reason}.</p>
            <p>On the server, run <code>corner render</code>.</p>
          </div>
          <p className="muted">Hub image <span data-testid="admin-image">{image}</span></p>
        </main>
      </div>
    );
  }
  const view = adminView(state.config, registry, image);
  const backups = loadBackups();
  const db = getDb();
  const themes = listThemes(db).map((e) => ({ builtin: e.builtin, theme: e.theme }));
  const active = activeThemeId(db);
  return (
    <div className="shell">
      <TopBar siteName={view.site} user={user} current="admin" />
      <main className="deck admin" data-testid="admin">
        <h2>Admin</h2>
        <section className="panel">
          <h3>This server</h3>
          <dl className="facts">
            <dt>Name</dt><dd data-testid="admin-site">{view.site}</dd>
            <dt>Host</dt>
            <dd data-testid="admin-hostname">{view.hostname ? <code>{view.hostname}.local</code> : <span className="muted">not known yet (run <code>corner render</code>)</span>}</dd>
            <dt>Core</dt><dd data-testid="admin-core">{view.core}</dd>
            <dt>Hub image</dt><dd data-testid="admin-image">{view.image}</dd>
          </dl>
          <p className="muted">Updates come later: for now, update with <code>corner up</code> on the server.</p>
        </section>
        {backups && (
          <section className="panel" data-testid="admin-backups">
            <h3>Backups</h3>
            {backups.made && (
              <dl className="facts">
                <dt>Last backup</dt>
                <dd><time dateTime={backups.made}>{new Date(backups.made).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" })}</time> ({backups.size})</dd>
                <dt>Kept</dt><dd>{backups.count}</dd>
              </dl>
            )}
            {backups.warnings.length > 0 && (
              <div className="notice">{backups.warnings.map((w) => <p key={w}>{w}</p>)}</div>
            )}
            <p className="muted">Settings, watch history and requests are saved. Films, shows and passwords in the server&apos;s <code>.env</code> file aren&apos;t.</p>
          </section>
        )}
        <section className="panel">
          <h3>Modules</h3>
          {view.modules.length === 0 ? (
            <p className="muted">No modules yet.</p>
          ) : (
            <div className="table-wrap">
              <table className="modules" data-testid="admin-modules">
                <thead>
                  <tr><th scope="col">Module</th><th scope="col">Version</th><th scope="col">State</th><th scope="col">What that means</th></tr>
                </thead>
                <tbody>
                  {view.modules.map((m) => (
                    <tr key={m.id} data-module={m.id} data-state={m.state}>
                      <th scope="row">{m.name}{m.name !== m.id && <span className="muted"> ({m.id})</span>}</th>
                      <td>{m.version || <span className="muted">–</span>}</td>
                      <td><span className={`state state-${m.state}`}>{STATE_LABELS[m.state]}</span></td>
                      <td className="muted">{m.detail}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
        {signInApps(state.config.modules.map((m) => m.id)).length > 0 && (
          <section className="panel" data-testid="admin-sign-in">
            <h3>Sign-in for the download apps</h3>
            <p className="muted">
              Off: anyone on the home network can open these apps and change things. On: they ask everyone for a login.
              The hub, requests and downloads work the same either way.
            </p>
            <SignIn minPassword={MIN_PASSWORD} />
          </section>
        )}
        <section className="panel">
          <h3>Themes</h3>
          <p className="muted">The theme is the same for everyone on this server. Each person still picks light, dark or auto at the top.</p>
          <Themes initial={themes} initialActive={active} />
        </section>
      </main>
      <footer className="footer muted">core {view.core} · hub {view.image}</footer>
    </div>
  );
}
