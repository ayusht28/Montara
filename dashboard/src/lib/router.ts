import { useSyncExternalStore } from "react";

export const ROUTES = ["overview", "chat", "vault", "lab", "quarantine", "distillation", "audit"] as const;
export type Route = (typeof ROUTES)[number];

// Hash routes work from any static host, so the API needs no fallback rule.
function read(): string {
  return window.location.hash;
}

function subscribe(notify: () => void) {
  window.addEventListener("hashchange", notify);
  return () => window.removeEventListener("hashchange", notify);
}

export function useRoute(): Route {
  const hash = useSyncExternalStore(subscribe, read);
  const name = hash.replace(/^#\/?/, "").split("?")[0] ?? "";
  return (ROUTES as readonly string[]).includes(name) ? (name as Route) : "overview";
}

export const href = (route: Route) => `#/${route}`;
