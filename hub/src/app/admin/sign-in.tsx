"use client";
/**
 * Sign-in for the download apps, in /admin (T-046): each app's state, and one
 * form to turn it on for the ticked ones with the same login. Different logins:
 * do it once per app. The apps keep the login; the hub never shows it again,
 * except qBittorrent's, which corner made.
 */
import { useCallback, useEffect, useState, type FormEvent } from "react";
import type { AppSignIn } from "../../core/sign-in";
import { send } from "./send";

const URL_ = "/api/admin/sign-in";
const QBIT = "qbittorrent";

export function stateText(app: AppSignIn): string {
  if (app.on === null) return app.problem ?? "Not known";
  if (!app.on) return "No login needed at home";
  return app.user ? `Asks for a login: ${app.user}` : "Asks for a login";
}

/** One line for what happened to several apps. */
export function outcome(done: string[], failed: string[], on: boolean): { text: string; error: boolean } {
  const parts = [];
  if (done.length) parts.push(`${done.join(", ")}: ${on ? "sign-in is on" : "no login needed at home"}.`);
  return { text: [...parts, ...failed].join(" "), error: failed.length > 0 };
}

export function SignIn({ minPassword }: { minPassword: number }) {
  const [apps, setApps] = useState<AppSignIn[] | null>(null);
  const [ticked, setTicked] = useState<string[]>([]);
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ text: string; error?: boolean } | null>(null);
  const [qbit, setQbit] = useState<{ username: string; password: string } | null>(null);

  const load = useCallback(async () => {
    const out = await send<{ apps: AppSignIn[] }>("GET", URL_).catch(() => null);
    if (out?.ok && out.data.apps) {
      setApps(out.data.apps);
      return true;
    }
    setMessage({ text: out?.data.error ?? "The hub isn't answering.", error: true });
    return false;
  }, []);
  useEffect(() => { void load(); }, [load]);

  async function change(ids: string[], on: boolean, login: object) {
    setBusy(true);
    setMessage(null);
    const done: string[] = [], failed: string[] = [];
    for (const id of ids) {
      const name = apps?.find((a) => a.id === id)?.name ?? id;
      const out = await send("PUT", URL_, { app: id, on, ...(on && id !== QBIT ? login : {}) }).catch(() => null);
      if (out?.ok) done.push(name);
      else failed.push(out?.data.error ?? `${name}: the hub isn't answering.`);
    }
    if (!(await load())) failed.push("The table couldn't be refreshed: reload the page.");
    setBusy(false);
    setMessage(outcome(done, failed, on));
    return done.length === ids.length;
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    if (data.get("password") !== data.get("again")) return setMessage({ text: "The two passwords aren't the same.", error: true });
    if (await change(ticked, true, { username: data.get("username") ?? "", password: data.get("password") ?? "" })) setEditing(false);
  }

  async function showQbit() {
    const out = await send<{ username: string; password: string }>("POST", `${URL_}/${QBIT}`, {}).catch(() => null);
    if (out?.ok && out.data.username && out.data.password) setQbit({ username: out.data.username, password: out.data.password });
    else setMessage({ text: out?.data.error ?? "The hub isn't answering.", error: true });
  }

  function edit(ids: string[]) {
    setTicked(ids);
    setMessage(null);
    setEditing(true);
  }

  if (!apps) return message ? <p className="notice" role="status">{message.text}</p> : <p className="muted">Asking the apps…</p>;
  const needsLogin = ticked.some((id) => id !== QBIT);
  const known = apps.filter((a) => a.on !== null);
  return (
    <div className="sign-in">
      <div className="table-wrap">
        <table className="modules">
          <thead><tr><th scope="col">App</th><th scope="col">Sign-in</th><th scope="col">What that means</th><th scope="col">Change</th></tr></thead>
          <tbody>
            {apps.map((app) => (
              <tr key={app.id} data-app={app.id} data-on={String(app.on)}>
                <th scope="row">{app.name}</th>
                <td><span className={`state ${app.on === null ? "state-missing" : app.on ? "state-builtin" : ""}`}>{app.on === null ? "Unknown" : app.on ? "On" : "Off"}</span></td>
                <td className="muted">{stateText(app)}</td>
                <td>
                  <span className="row">
                    {app.on === false && <button type="button" disabled={busy} onClick={() => edit([app.id])}>Turn on</button>}
                    {app.on && app.id !== QBIT && <button type="button" disabled={busy} onClick={() => edit([app.id])}>New login</button>}
                    {app.on && <button type="button" disabled={busy} onClick={() => change([app.id], false, {})}>Turn off</button>}
                    {app.id === QBIT && !qbit && <button type="button" onClick={showQbit}>Show login</button>}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {qbit && (
        <p className="row">qBittorrent: user <code>{qbit.username}</code>, password <code>{qbit.password}</code>
          <button type="button" onClick={() => setQbit(null)}>Hide</button>
        </p>
      )}
      {message && <p className={message.error ? "notice" : "muted"} role="status">{message.text}</p>}
      {editing ? (
        <form className="sign-in-form" onSubmit={submit}>
          <fieldset>
            <legend>Ask for a login in</legend>
            {known.map((app) => (
              <label key={app.id}>
                <input type="checkbox" checked={ticked.includes(app.id)}
                  onChange={(e) => setTicked(e.target.checked ? [...ticked, app.id] : ticked.filter((id) => id !== app.id))} />
                {" "}{app.name}
              </label>
            ))}
          </fieldset>
          {needsLogin && (
            <>
              <label>User name <input name="username" required maxLength={128} autoComplete="off" defaultValue="admin" /></label>
              <label>Password <input name="password" type="password" required minLength={minPassword} maxLength={128} autoComplete="new-password" /></label>
              <label>Password again <input name="again" type="password" required maxLength={128} autoComplete="new-password" /></label>
              <p className="muted">Write it down: the hub can&apos;t show it later, only set a new one. For a different login per app, do this once for each.</p>
            </>
          )}
          {ticked.includes(QBIT) && <p className="muted">qBittorrent keeps its own login, because Sonarr and Radarr use it too. Show login prints it.</p>}
          <span className="row">
            <button type="submit" className="primary" disabled={busy || ticked.length === 0}>{busy ? "Saving…" : "Ask for a login"}</button>
            <button type="button" disabled={busy} onClick={() => setEditing(false)}>Cancel</button>
          </span>
        </form>
      ) : (
        known.some((a) => !a.on) && known.length > 1 && (
          <button type="button" disabled={busy} onClick={() => edit(known.filter((a) => !a.on).map((a) => a.id))}>Turn on for all…</button>
        )
      )}
    </div>
  );
}
