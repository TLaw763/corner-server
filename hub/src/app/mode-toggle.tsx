"use client";
/** Each person's light/dark/auto switch (D-023); the theme itself is the install's. */
import { useState } from "react";
import { MODE_EVENT, type Mode, modeCookie, nextMode } from "../core/mode";

const LABEL: Record<Mode, string> = { auto: "Auto", light: "Light", dark: "Dark" };

export function ModeToggle({ initial }: { initial: Mode }) {
  const [mode, setMode] = useState<Mode>(initial);
  function change() {
    const next = nextMode(mode);
    document.cookie = modeCookie(next);
    if (next === "auto") delete document.documentElement.dataset.mode;
    else document.documentElement.dataset.mode = next;
    setMode(next);
    window.dispatchEvent(new CustomEvent(MODE_EVENT, { detail: next }));
  }
  return (
    <button type="button" className="mode-toggle" onClick={change} data-testid="mode-toggle"
            title="Light, dark, or follow this device" aria-label={`Appearance: ${LABEL[mode]}. Change`}>
      {LABEL[mode]}
    </button>
  );
}
