"use client";
/**
 * Themes in /admin (T-023 step 3): pick the install's theme, make one from any
 * theme with a live preview, import a theme file, export any theme, delete
 * custom ones. The server checks every theme again (parseTheme); the checks
 * here only explain problems sooner.
 */
import { useMemo, useState, type CSSProperties } from "react";
import { BACKDROPS, backdropUrl } from "../../core/backdrops";
import { COLOR_KEYS, RADIUS_KEYS, parseTheme, type ColorKey, type Theme } from "../../core/theme";

export interface ThemeItem {
  builtin: boolean;
  theme: Theme;
}

const COLOR_LABELS: Record<ColorKey, string> = {
  bg: "Page background",
  surface: "Panels and bars",
  "surface-2": "Inputs, hovered items",
  fg: "Text",
  muted: "Secondary text",
  border: "Borders",
  accent: "Accent (links, selected, main buttons)",
  "accent-fg": "Text on accent",
  ok: "OK",
  warn: "Warning",
  danger: "Danger",
};
const RADIUS_LABELS = { lg: "Large (panels)", md: "Medium (buttons)", sm: "Small (tags)" };

type Mode = "light" | "dark";
type Editing = { draft: Theme; isNew: boolean };

/** An id from a name: "Sam's Blue" → "sam-s-blue". */
export function idFromName(name: string): string {
  return name.toLowerCase().normalize("NFKD").replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 40).replace(/-+$/, "");
}

function copyOf(theme: Theme, taken: Set<string>): Theme {
  const name = `${theme.name} copy`.slice(0, 40);
  const base = idFromName(name) || "theme";
  let id = base;
  for (let n = 2; taken.has(id); n++) id = `${base.slice(0, 36).replace(/-+$/, "")}-${n}`;
  return { ...structuredClone(theme), id, name };
}

/** The theme's variables, for an element that previews it. */
function previewStyle(theme: Theme, mode: Mode): CSSProperties {
  const style: Record<string, string> = {
    "--corner-font": theme.font,
    "--corner-radius-lg": theme.radius.lg,
    "--corner-radius-md": theme.radius.md,
    "--corner-radius-sm": theme.radius.sm,
    "--corner-blur": theme.blur ?? "0px",
    colorScheme: mode,
  };
  const backdrop = theme.backdrop ? BACKDROPS[theme.backdrop] : undefined;
  // Always set, or the preview would show the install's own backdrop through.
  style["--corner-backdrop"] = backdrop ? `url("${backdropUrl(backdrop, mode === "light" ? backdrop.light : backdrop.dark)}")` : "none";
  for (const k of COLOR_KEYS) style[`--corner-${k}`] = theme[mode][k];
  return style as CSSProperties;
}

async function send(method: string, url: string, body?: unknown): Promise<{ ok: boolean; data: { error?: string; problems?: string[] } }> {
  const res = await fetch(url, {
    method,
    headers: body === undefined ? {} : { "content-type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  let data: { error?: string; problems?: string[] } = {};
  try {
    data = await res.json();
  } catch {
    data = { error: `The hub answered ${res.status}.` };
  }
  return { ok: res.ok, data };
}

/** Show the install's new theme: the page reloads, so its backdrop and mood apply too. */
function showNewTheme() {
  window.location.reload();
}

function Swatches({ theme }: { theme: Theme }) {
  return (
    <span className="swatches" aria-hidden="true">
      {(["light", "dark"] as const).map((mode) => (
        <span key={mode} className="swatch-set" style={{ background: theme[mode].bg, borderColor: theme[mode].border }}>
          {(["surface", "fg", "accent"] as const).map((k) => <span key={k} className="swatch" style={{ background: theme[mode][k] }} />)}
        </span>
      ))}
    </span>
  );
}

function Preview({ theme, mode }: { theme: Theme; mode: Mode }) {
  return (
    <div className="theme-preview" style={previewStyle(theme, mode)} data-testid="theme-preview">
      <div className="tp-bar"><span className="tp-mark">S</span><strong>Site name</strong><span className="tp-muted">12:30</span></div>
      <div className="tp-dock"><span className="tp-item tp-current">Series</span><span className="tp-item">Movies</span></div>
      <div className="tp-panel">
        <strong>A panel</strong>
        <p>Text on a panel, with a <a href="#preview" onClick={(e) => e.preventDefault()}>link</a>.</p>
        <p className="tp-muted">Secondary text</p>
        <p className="tp-states"><span style={{ color: "var(--corner-ok)" }}>OK</span> <span style={{ color: "var(--corner-warn)" }}>Warning</span> <span style={{ color: "var(--corner-danger)" }}>Danger</span></p>
        <span className="tp-input">An input</span> <span className="tp-button">Main button</span>
      </div>
    </div>
  );
}

function ColorRow({ label, value, onChange }: { label: string; value: string; onChange: (v: string) => void }) {
  const hex6 = /^#[0-9a-f]{6}$/i.test(value);
  return (
    <label className="color-row">
      <span>{label}</span>
      {/* The picker only does #rrggbb; other colours (rgba, #rgb) are edited as text. */}
      <input type="color" value={hex6 ? value : "#000000"} disabled={!hex6} onChange={(e) => onChange(e.target.value)} aria-label={`${label}: pick`} />
      <input type="text" value={value} onChange={(e) => onChange(e.target.value.trim())} spellCheck={false} aria-label={`${label}: value`} />
    </label>
  );
}

function Editor({ editing, onCancel, onSaved }: { editing: Editing; onCancel: () => void; onSaved: (t: Theme) => void }) {
  const [draft, setDraft] = useState<Theme>(editing.draft);
  const [mode, setMode] = useState<Mode>("light");
  const [idTouched, setIdTouched] = useState(!editing.isNew);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const problems = useMemo(() => parseTheme(draft).problems ?? [], [draft]);

  const set = (patch: Partial<Theme>) => setDraft((d) => ({ ...d, ...patch }));
  const setName = (name: string) => set(idTouched ? { name } : { name, id: idFromName(name) });

  async function save() {
    setSaving(true);
    setError(null);
    const out = editing.isNew
      ? await send("POST", "/api/admin/themes", draft)
      : await send("PUT", `/api/admin/themes/${encodeURIComponent(draft.id)}`, draft);
    setSaving(false);
    if (out.ok) onSaved(draft);
    else setError(out.data.error ?? "The theme wasn't saved.");
  }

  return (
    <div className="theme-editor" data-testid="theme-editor">
      <div className="theme-fields">
        <h4>{editing.isNew ? "New theme" : `Edit “${editing.draft.name}”`}</h4>
        <label>Name <input type="text" value={draft.name} maxLength={40} onChange={(e) => setName(e.target.value)} /></label>
        <label>Id (used in file names)
          <input type="text" value={draft.id} maxLength={40} disabled={!editing.isNew} spellCheck={false}
                 onChange={(e) => { setIdTouched(true); set({ id: e.target.value.trim() }); }} />
        </label>
        <label>Font <input type="text" value={draft.font} maxLength={200} spellCheck={false} onChange={(e) => set({ font: e.target.value })} /></label>
        <label>Backdrop (a picture behind the hub; it changes with the time of day)
          <select value={draft.backdrop ?? ""} onChange={(e) => setDraft((d) => {
            const { backdrop: _drop, ...rest } = d;
            return e.target.value ? { ...rest, backdrop: e.target.value } : rest;
          })}>
            <option value="">None</option>
            {Object.values(BACKDROPS).map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
          </select>
        </label>
        <label>Glass blur behind bars and panels (e.g. 12px; empty for none)
          <input type="text" value={draft.blur ?? ""} spellCheck={false} onChange={(e) => setDraft((d) => {
            const { blur: _drop, ...rest } = d;
            const v = e.target.value.trim();
            return v ? { ...rest, blur: v } : rest;
          })} />
        </label>
        <fieldset>
          <legend>Corners</legend>
          {RADIUS_KEYS.map((k) => (
            <label key={k} className="color-row"><span>{RADIUS_LABELS[k]}</span>
              <input type="text" value={draft.radius[k]} spellCheck={false}
                     onChange={(e) => set({ radius: { ...draft.radius, [k]: e.target.value.trim() } })} />
            </label>
          ))}
        </fieldset>
        <fieldset>
          <legend>Colours for
            <span className="segmented" role="group" aria-label="Which colours to edit">
              {(["light", "dark"] as const).map((m) => (
                <button key={m} type="button" aria-pressed={mode === m} onClick={() => setMode(m)}>{m === "light" ? "Light" : "Dark"}</button>
              ))}
            </span>
          </legend>
          {COLOR_KEYS.map((k) => (
            <ColorRow key={`${mode}-${k}`} label={COLOR_LABELS[k]} value={draft[mode][k]}
                      onChange={(v) => setDraft((d) => ({ ...d, [mode]: { ...d[mode], [k]: v } }))} />
          ))}
        </fieldset>
      </div>
      <div className="theme-side">
        <p className="muted">Preview ({mode})</p>
        <Preview theme={draft} mode={mode} />
        {problems.length > 0 && (
          <ul className="notice problems" data-testid="theme-problems">{problems.map((p) => <li key={p}>{p}</li>)}</ul>
        )}
        {error && <p className="notice" role="alert">{error}</p>}
        <div className="row">
          <button type="button" className="primary" onClick={save} disabled={saving || problems.length > 0}>{saving ? "Saving…" : "Save theme"}</button>
          <button type="button" onClick={onCancel}>Cancel</button>
        </div>
      </div>
    </div>
  );
}

export function Themes({ initial, initialActive }: { initial: ThemeItem[]; initialActive: string }) {
  const [themes, setThemes] = useState<ThemeItem[]>(initial);
  const [active, setActive] = useState(initialActive);
  const [editing, setEditing] = useState<Editing | null>(null);
  const [message, setMessage] = useState<{ text: string; error?: boolean } | null>(null);
  const taken = new Set(themes.map((t) => t.theme.id));

  async function reload() {
    const res = await fetch("/api/admin/themes", { cache: "no-store" });
    if (!res.ok) return;
    const data = (await res.json()) as { active: string; themes: ThemeItem[] };
    setThemes(data.themes);
    setActive(data.active);
  }

  async function use(id: string) {
    const out = await send("PUT", "/api/admin/theme", { id });
    if (!out.ok) return setMessage({ text: out.data.error ?? "That didn't work.", error: true });
    setActive(id);
    showNewTheme();
  }

  async function remove(item: ThemeItem) {
    if (!window.confirm(`Delete the theme “${item.theme.name}”? Export it first if you may want it back.`)) return;
    const out = await send("DELETE", `/api/admin/themes/${encodeURIComponent(item.theme.id)}`);
    if (!out.ok) return setMessage({ text: out.data.error ?? "That didn't work.", error: true });
    if (item.theme.id === active) return showNewTheme();
    setMessage({ text: `Deleted “${item.theme.name}”.` });
    await reload();
  }

  async function importFile(file: File | undefined) {
    if (!file) return;
    let data: unknown;
    try {
      data = JSON.parse(await file.text());
    } catch {
      return setMessage({ text: `${file.name} isn't a theme file (not JSON).`, error: true });
    }
    const out = await send("POST", "/api/admin/themes", data);
    if (!out.ok) return setMessage({ text: `${file.name}: ${out.data.error ?? "not imported"}`, error: true });
    setMessage({ text: `Imported ${file.name}.` });
    await reload();
  }

  async function saved(theme: Theme) {
    setEditing(null);
    setMessage({ text: `Saved “${theme.name}”.${theme.id === active ? "" : " Press Use to make it this server's theme."}` });
    if (theme.id === active) return showNewTheme();
    await reload();
  }

  return (
    <div className="themes" data-testid="admin-themes">
      {message && <p className={message.error ? "notice" : "muted"} role="status">{message.text}</p>}
      <ul className="theme-list">
        {themes.map((item) => {
          const t = item.theme;
          const isActive = t.id === active;
          return (
            <li key={t.id} className="theme-item" data-theme={t.id} aria-current={isActive ? "true" : undefined}>
              <Swatches theme={t} />
              <span className="theme-name"><strong>{t.name}</strong> <span className="muted">{item.builtin ? "built in" : t.id}</span></span>
              <span className="row">
                {isActive ? <span className="state state-builtin">In use</span>
                  : <button type="button" onClick={() => use(t.id)}>Use</button>}
                <button type="button" onClick={() => setEditing({ draft: copyOf(t, taken), isNew: true })}>Copy</button>
                {!item.builtin && <button type="button" onClick={() => setEditing({ draft: structuredClone(t), isNew: false })}>Edit</button>}
                <a className="button" href={`/api/admin/themes/${encodeURIComponent(t.id)}`} download>Export</a>
                {!item.builtin && <button type="button" className="danger" onClick={() => remove(item)}>Delete</button>}
              </span>
            </li>
          );
        })}
      </ul>
      {editing ? (
        <Editor key={editing.draft.id + String(editing.isNew)} editing={editing} onCancel={() => setEditing(null)} onSaved={saved} />
      ) : (
        <p className="muted">To make a theme, press Copy on the one closest to what you want. To add a theme file: {" "}
          <label className="button file-button">Import…
            <input type="file" accept="application/json,.json" onChange={(e) => { importFile(e.target.files?.[0]); e.target.value = ""; }} />
          </label>
        </p>
      )}
    </div>
  );
}
