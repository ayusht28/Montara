import { useCallback, useEffect, useRef, useState } from "react";
import { errorText } from "./api";

export interface Loadable<T> {
  data: T | null;
  error: string | null;
  loading: boolean;
  reload: () => void;
}

/** Loads on mount and whenever `key` changes. Keeps the last data on screen while reloading. */
export function useLoad<T>(load: (signal: AbortSignal) => Promise<T>, key = ""): Loadable<T> {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [turn, setTurn] = useState(0);
  const latest = useRef(load);
  latest.current = load;

  useEffect(() => {
    const control = new AbortController();
    setLoading(true);
    latest
      .current(control.signal)
      .then((value) => {
        if (control.signal.aborted) return;
        setData(value);
        setError(null);
        setLoading(false);
      })
      .catch((cause: unknown) => {
        if (control.signal.aborted) return;
        setError(errorText(cause));
        setLoading(false);
      });
    return () => control.abort();
  }, [key, turn]);

  const reload = useCallback(() => setTurn((n) => n + 1), []);
  return { data, error, loading, reload };
}

export function useDebounced<T>(value: T, ms = 250): T {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), ms);
    return () => clearTimeout(timer);
  }, [value, ms]);
  return settled;
}

export type Theme = "dark" | "light";

export function useTheme(): [Theme, () => void] {
  const [theme, setTheme] = useState<Theme>(
    document.documentElement.dataset.theme === "light" ? "light" : "dark",
  );
  const toggle = () => {
    const next: Theme = theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try {
      localStorage.setItem("montara-theme", next);
    } catch {
      // Storage can be blocked. The choice then lasts until the page is reloaded.
    }
    setTheme(next);
  };
  return [theme, toggle];
}
