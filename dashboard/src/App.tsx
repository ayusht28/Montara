import {
  Archive,
  ChartNoAxesColumn,
  History,
  Menu,
  MessageSquareText,
  Moon,
  ShieldCheck,
  Sun,
  TriangleAlert,
  X,
  type LucideIcon,
} from "lucide-react";
import { lazy, Suspense, useCallback, useEffect, useRef, useState, type ComponentType } from "react";
import { ErrorNote, Loading } from "./components/ui";
import { api, type Health } from "./lib/api";
import { useLoad, useTheme, type Loadable } from "./lib/hooks";
import { href, useRoute, type Route } from "./lib/router";

const PAGES: Record<Route, { label: string; icon: LucideIcon; view: ComponentType }> = {
  chat: { label: "Chat", icon: MessageSquareText, view: lazy(() => import("./pages/Chat")) },
  timeline: { label: "Memory Timeline", icon: History, view: lazy(() => import("./pages/Timeline")) },
  vault: { label: "Memory Vault", icon: Archive, view: lazy(() => import("./pages/Vault")) },
  distillation: { label: "Distillation", icon: ChartNoAxesColumn, view: lazy(() => import("./pages/Distillation")) },
  safety: { label: "Safety", icon: ShieldCheck, view: lazy(() => import("./pages/Safety")) },
};

function Brand({ tagline }: { tagline?: boolean }) {
  return (
    <a href={href("chat")} className="block rounded-lg">
      <span className="block text-[1.375rem] leading-tight font-semibold tracking-[-0.03em]">Montara</span>
      {tagline && <span className="mt-1 block text-[0.8125rem] text-soft">Facts change. Montara keeps up.</span>}
    </a>
  );
}

function Nav({ current, onPick }: { current: Route; onPick?: () => void }) {
  return (
    <nav aria-label="Pages">
      <ul className="space-y-1">
        {(Object.keys(PAGES) as Route[]).map((route) => {
          const { label, icon: Icon } = PAGES[route];
          const active = route === current;
          return (
            <li key={route}>
              <a
                href={href(route)}
                onClick={onPick}
                aria-current={active ? "page" : undefined}
                className={
                  "flex min-h-11 items-center gap-3 rounded-lg px-3 transition-colors " +
                  (active ? "bg-accent-wash font-semibold text-accent" : "text-soft hover:bg-raised hover:text-ink")
                }
              >
                <Icon aria-hidden className="size-[1.125rem]" />
                {label}
              </a>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

function ThemeButton() {
  const [theme, toggle] = useTheme();
  const next = theme === "dark" ? "light" : "dark";
  const Icon = theme === "dark" ? Sun : Moon;
  return (
    <button
      type="button"
      onClick={toggle}
      className="flex min-h-11 w-full items-center gap-3 rounded-lg px-3 text-soft hover:bg-raised hover:text-ink"
    >
      <Icon aria-hidden className="size-[1.125rem]" />
      Use {next} mode
    </button>
  );
}

function Status({ health }: { health: Loadable<Health> }) {
  const { data, error } = health;
  if (error)
    return <p className="px-3 text-sm text-soft">API not reachable</p>;
  if (!data) return <p className="px-3 text-sm text-soft">Checking the API</p>;
  const rows = [
    {
      name: "Keep model",
      state: data.demo ? "Demo rules" : data.gate_ready ? (data.model?.display_name ?? "Ready") : "Not ready",
      on: data.gate_ready && !data.demo,
    },
    {
      name: "Relation decision",
      state: !data.gate_ready ? "Not ready" : !data.relation_available ? "None yet" : data.demo ? "Demo rules" : (data.relation_model?.display_name ?? "Ready"),
      on: data.relation_available && !data.demo,
    },
    { name: "Language model", state: data.llm_ready ? "Ready" : "Not loaded", on: data.llm_ready },
  ];
  return (
    <dl className="space-y-1.5 px-3 text-sm">
      {rows.map((row) => (
        <div key={row.name} className="flex justify-between gap-3">
          <dt className="text-soft">{row.name}</dt>
          <dd className={"min-w-0 text-right " + (row.on ? "font-medium text-accent" : "text-ink")}>{row.state}</dd>
        </div>
      ))}
    </dl>
  );
}

function MobileMenu({ current, health, onClose }: { current: Route; health: Loadable<Health>; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const node = ref.current;
    if (node && !node.open) node.showModal();
    return () => node?.close();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label="Menu"
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onClick={(event) => event.target === event.currentTarget && onClose()}
      className="m-0 h-dvh max-h-none w-72 max-w-[85vw] border-r border-line bg-side p-0 text-ink"
    >
      <div className="flex min-h-full flex-col gap-6 p-4">
        <div className="flex items-center justify-between">
          <Brand />
          <button type="button" aria-label="Close menu" onClick={onClose} className="grid size-11 place-items-center rounded-lg hover:bg-raised">
            <X aria-hidden className="size-5" />
          </button>
        </div>
        <Nav current={current} onPick={onClose} />
        <div className="mt-auto space-y-3 border-t border-line pt-4">
          <Status health={health} />
          <ThemeButton />
        </div>
      </div>
    </dialog>
  );
}

export default function App() {
  const route = useRoute();
  const health = useLoad(api.health, route);
  const [menu, setMenu] = useState(false);
  const main = useRef<HTMLElement>(null);
  const first = useRef(true);
  const closeMenu = useCallback(() => setMenu(false), []);
  const { label, view: View } = PAGES[route];

  useEffect(() => {
    document.title = `${label} | Montara`;
    // On navigation, move focus to the new page so keyboard and screen reader users follow.
    if (first.current) first.current = false;
    else {
      window.scrollTo(0, 0);
      main.current?.focus({ preventScroll: true });
    }
  }, [label]);

  return (
    <div className="lg:grid lg:grid-cols-[15.5rem_minmax(0,1fr)]">
      <button
        type="button"
        onClick={() => main.current?.focus()}
        className="sr-only rounded-lg bg-accent px-4 py-2 text-accent-ink focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-20"
      >
        Skip to content
      </button>

      <aside className="sticky top-0 hidden h-dvh flex-col gap-10 overflow-y-auto border-r border-line bg-side p-4 pt-8 lg:flex">
        <div className="px-3">
          <Brand tagline />
        </div>
        <Nav current={route} />
        <div className="mt-auto space-y-3 border-t border-line pt-4">
          <Status health={health} />
          <ThemeButton />
        </div>
      </aside>

      <div className="min-w-0">
        <div className="sticky top-0 z-10">
        <header className="flex items-center justify-between border-b border-line bg-side px-4 py-2 lg:hidden">
          <Brand />
          <button
            type="button"
            aria-label="Open menu"
            aria-expanded={menu}
            onClick={() => setMenu(true)}
            className="grid size-11 place-items-center rounded-lg hover:bg-raised"
          >
            <Menu aria-hidden className="size-5" />
          </button>
        </header>

        {health.data?.demo && (
          <section aria-label="Demo notice" className="flex items-start gap-3 border-b border-line bg-raised px-4 py-2.5 lg:px-10">
            <TriangleAlert aria-hidden className="mt-0.5 size-5 shrink-0" />
            <p>
              <strong className="font-semibold">Demo rules, not the trained model.</strong> The keep and relation decisions in this app mean nothing.
            </p>
          </section>
        )}
        </div>

        <main ref={main} tabIndex={-1} className="mx-auto max-w-[76rem] px-4 pt-8 pb-20 outline-none lg:px-12 lg:pt-14">
          {health.error && (
            <div className="mb-8">
              <ErrorNote title="The Montara API is not answering" message={health.error} onRetry={health.reload} />
            </div>
          )}
          {health.data && !health.data.gate_ready && !health.error && (
            <div className="mb-8">
              <ErrorNote
                title="New messages cannot be checked yet"
                message={health.data.detail ?? "The model is not ready."}
                onRetry={health.reload}
              />
            </div>
          )}
          <Suspense fallback={<Loading label={`Loading ${label}`} />}>
            <View key={route} />
          </Suspense>
        </main>
      </div>
      {menu && <MobileMenu current={route} health={health} onClose={closeMenu} />}
    </div>
  );
}
