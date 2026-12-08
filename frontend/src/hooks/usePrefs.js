import { useCallback, useState } from "react";

const KEY = "sepsiswatch.prefs";
const DEFAULTS = { replaySpeed: 1, showThreshold: true };

export function loadPrefs() {
  try {
    return { ...DEFAULTS, ...JSON.parse(localStorage.getItem(KEY) || "{}") };
  } catch {
    return { ...DEFAULTS };
  }
}

/** Preferences kept in this browser only. */
export default function usePrefs() {
  const [prefs, setPrefs] = useState(loadPrefs);
  const update = useCallback((patch) => {
    setPrefs((old) => {
      const next = { ...old, ...patch };
      try { localStorage.setItem(KEY, JSON.stringify(next)); } catch { /* storage unavailable */ }
      return next;
    });
  }, []);
  return [prefs, update];
}