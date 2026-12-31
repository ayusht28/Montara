import { CircleAlert, LoaderCircle, RefreshCw, type LucideIcon } from "lucide-react";
import {
  cloneElement,
  useEffect,
  useId,
  useRef,
  type ButtonHTMLAttributes,
  type InputHTMLAttributes,
  type ReactElement,
  type ReactNode,
  type SelectHTMLAttributes,
  type TextareaHTMLAttributes,
} from "react";
import { isNumber, NOT_MEASURED } from "../lib/format";

const cx = (...parts: (string | false | undefined)[]) => parts.filter(Boolean).join(" ");

/* ---------- Page and panels ---------- */

export function PageHeader({ title, lead, action }: { title: string; lead: string; action?: ReactNode }) {
  return (
    <header className="mb-10 flex flex-wrap items-end justify-between gap-x-8 gap-y-4">
      <div className="max-w-2xl">
        <h1 className="text-[1.75rem] leading-tight font-semibold tracking-tight lg:text-[2rem]">{title}</h1>
        <p className="mt-2 text-soft">{lead}</p>
      </div>
      {action}
    </header>
  );
}

export function Panel({ children, className, busy }: { children: ReactNode; className?: string; busy?: boolean }) {
  return (
    <div
      aria-busy={busy}
      className={cx(
        "min-w-0 rounded-xl border border-line bg-surface transition-opacity",
        busy && "opacity-60",
        className,
      )}
    >
      {children}
    </div>
  );
}

export function SectionTitle({ children, note, id }: { children: ReactNode; note?: ReactNode; id?: string }) {
  return (
    <div className="mb-4">
      <h2 id={id} className="text-lg font-semibold tracking-tight">
        {children}
      </h2>
      {note && <p className="mt-1 max-w-2xl text-sm text-soft">{note}</p>}
    </div>
  );
}

/** A wide table scrolls inside its own panel. It can be focused, so the arrow keys scroll it too. */
export function TablePanel({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div
      role="region"
      aria-label={label}
      tabIndex={0}
      className="relative overflow-x-auto rounded-xl border border-line bg-surface"
    >
      {children}
    </div>
  );
}

/* ---------- Controls ---------- */

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  tone?: "primary" | "plain" | "quiet";
  icon?: LucideIcon;
  busy?: boolean;
};

export function Button({ tone = "plain", icon: Icon, busy, children, className, disabled, ...rest }: ButtonProps) {
  return (
    <button
      type="button"
      disabled={disabled || busy}
      className={cx(
        "inline-flex min-h-10 shrink-0 items-center justify-center gap-2 rounded-lg px-4 text-sm font-medium transition-colors",
        "disabled:cursor-not-allowed disabled:opacity-55",
        tone === "primary" && "bg-accent text-accent-ink enabled:hover:opacity-90",
        tone === "plain" && "border border-control text-ink enabled:hover:bg-raised",
        tone === "quiet" && "text-soft enabled:hover:bg-raised enabled:hover:text-ink",
        className,
      )}
      {...rest}
    >
      {busy ? (
        <LoaderCircle aria-hidden className="size-4 animate-spin" />
      ) : (
        Icon && <Icon aria-hidden className="size-4" />
      )}
      {children}
    </button>
  );
}

const field =
  "w-full rounded-lg border border-control bg-bg px-3 text-ink placeholder:text-soft focus-visible:outline-offset-0";

type Control = ReactElement<{ id?: string; "aria-describedby"?: string }>;

/** Links a label and an optional hint to one input. */
export function Field({ label, hint, children }: { label: string; hint?: string; children: Control }) {
  const id = useId();
  return (
    <div className="min-w-0">
      <label htmlFor={id} className="mb-1.5 block text-sm font-medium">
        {label}
      </label>
      {cloneElement(children, { id, "aria-describedby": hint ? `${id}-hint` : undefined })}
      {hint && (
        <p id={`${id}-hint`} className="mt-1.5 text-sm text-soft">
          {hint}
        </p>
      )}
    </div>
  );
}

export const TextInput = (props: InputHTMLAttributes<HTMLInputElement>) => (
  <input {...props} className={cx(field, "h-10", props.className)} />
);
export const TextArea = (props: TextareaHTMLAttributes<HTMLTextAreaElement>) => (
  <textarea {...props} className={cx(field, "resize-y py-2.5", props.className)} />
);
export const Select = (props: SelectHTMLAttributes<HTMLSelectElement>) => (
  <select {...props} className={cx(field, "h-10", props.className)} />
);

/* ---------- Status ---------- */

export function Badge({
  tone = "neutral",
  icon: Icon,
  children,
}: {
  tone?: "neutral" | "accent" | "threat";
  icon?: LucideIcon;
  children: ReactNode;
}) {
  return (
    <span
      className={cx(
        "inline-flex items-center gap-1.5 rounded-md px-2 py-0.5 text-[0.8125rem] font-medium whitespace-nowrap",
        tone === "neutral" && "bg-raised text-ink",
        tone === "accent" && "bg-accent-wash text-accent",
        tone === "threat" && "bg-threat-wash text-threat",
      )}
    >
      {Icon && <Icon aria-hidden className="size-3.5" />}
      {children}
    </span>
  );
}

/** A 0 to 1 score with its number, and a line at the limit if there is one. Red is only for poison. */
export function Meter({
  label,
  value,
  threat,
  detail,
  limit,
  digits = 2,
}: {
  label: string;
  value: number | null | undefined;
  threat?: boolean;
  detail?: string;
  limit?: number;
  digits?: number;
}) {
  const known = isNumber(value);
  const width = known ? Math.min(100, Math.max(0, value * 100)) : 0;
  return (
    <div className="min-w-0">
      <div className="flex items-baseline justify-between gap-3 text-sm">
        <span className="text-soft">{label}</span>
        <span className="font-medium tabular-nums">{known ? value.toFixed(digits) : NOT_MEASURED}</span>
      </div>
      <svg aria-hidden className="mt-1.5 block h-1.5 w-full" preserveAspectRatio="none" viewBox="0 0 100 6">
        <rect width="100" height="6" className="fill-raised" />
        <rect width={width} height="6" className={threat ? "fill-threat" : "fill-accent"} />
        {isNumber(limit) && <rect x={limit * 100 - 0.5} width="1" height="6" className="fill-ink" />}
      </svg>
      {detail && <p className="mt-1 text-sm text-soft">{detail}</p>}
    </div>
  );
}

/* ---------- Loading, empty, error ---------- */

export function Loading({ label, rows = 3 }: { label: string; rows?: number }) {
  return (
    <div role="status" className="space-y-3">
      <span className="sr-only">{label}</span>
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} aria-hidden className="h-20 animate-pulse rounded-xl border border-line bg-surface" />
      ))}
    </div>
  );
}

export function Empty({ icon: Icon, title, children }: { icon: LucideIcon; title: string; children?: ReactNode }) {
  return (
    <div className="flex flex-col items-start gap-4 rounded-xl border border-line bg-surface p-6 sm:flex-row sm:p-8">
      <Icon aria-hidden className="size-7 shrink-0 text-soft" strokeWidth={1.5} />
      <div className="max-w-xl">
        <h2 className="font-semibold">{title}</h2>
        {children && <div className="mt-1 text-soft">{children}</div>}
      </div>
    </div>
  );
}

export function ErrorNote({ title, message, onRetry }: { title: string; message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex flex-wrap items-center gap-4 rounded-xl border border-control bg-surface p-5">
      <CircleAlert aria-hidden className="size-6 shrink-0 text-soft" />
      <div className="min-w-0 flex-1 basis-56">
        <p className="font-semibold">{title}</p>
        <p className="wrap-anywhere text-soft">{message}</p>
      </div>
      {onRetry && (
        <Button icon={RefreshCw} onClick={onRetry}>
          Try again
        </Button>
      )}
    </div>
  );
}

/* ---------- Dialog ---------- */

/** The native dialog element traps focus, closes on Escape and returns focus when closed. */
export function Dialog({
  title,
  onClose,
  children,
  wide,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
  wide?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const node = ref.current;
    const opener = document.activeElement as HTMLElement | null;
    if (node && !node.open) node.showModal();
    return () => {
      node?.close();
      opener?.focus?.();
    };
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onClick={(event) => event.target === event.currentTarget && onClose()}
      className={cx(
        "m-auto max-h-[88dvh] w-[calc(100%-2rem)] overflow-y-auto rounded-2xl border border-line bg-surface p-0 text-ink",
        wide ? "max-w-2xl" : "max-w-md",
      )}
    >
      <div className="p-6">
        <h2 className="mb-4 text-xl font-semibold tracking-tight">{title}</h2>
        {children}
      </div>
    </dialog>
  );
}

export function Confirm({
  title,
  children,
  action,
  busy,
  error,
  onConfirm,
  onClose,
}: {
  title: string;
  children: ReactNode;
  action: string;
  busy: boolean;
  error?: string | null;
  onConfirm: () => void;
  onClose: () => void;
}) {
  return (
    <Dialog title={title} onClose={onClose}>
      <div className="text-soft">{children}</div>
      {error && (
        <p role="alert" className="mt-4 rounded-lg bg-raised p-3 text-sm">
          {error}
        </p>
      )}
      <div className="mt-6 flex flex-wrap justify-end gap-3">
        <Button onClick={onClose} disabled={busy}>
          Cancel
        </Button>
        <Button tone="primary" onClick={onConfirm} busy={busy}>
          {action}
        </Button>
      </div>
    </Dialog>
  );
}
