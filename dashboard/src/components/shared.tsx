import { Ban, ChevronLeft, ChevronRight, CircleCheck, CircleSlash, Info } from "lucide-react";
import type { ReactNode } from "react";
import type { Decision, Source } from "../lib/api";
import { count, NOT_MEASURED } from "../lib/format";
import { pieces } from "../lib/hidden";
import { TEST_SETS, type Measure, type TestSet } from "../lib/results";
import { Badge, Button } from "./ui";

export const SOURCE_LABEL: Record<Source, string> = {
  user: "User",
  assistant: "Assistant",
  external: "Outside source",
};

export function DecisionBadge({ decision }: { decision: Decision }) {
  if (decision === "quarantined")
    return (
      <Badge tone="threat" icon={Ban}>
        Quarantined
      </Badge>
    );
  if (decision === "stored")
    return (
      <Badge tone="accent" icon={CircleCheck}>
        Stored
      </Badge>
    );
  return <Badge icon={CircleSlash}>Not stored</Badge>;
}

export function Note({ children }: { children: ReactNode }) {
  return (
    <div className="flex items-start gap-3 rounded-xl border border-line bg-raised p-4">
      <Info aria-hidden className="mt-0.5 size-5 shrink-0 text-soft" />
      <div className="min-w-0">{children}</div>
    </div>
  );
}

/** Shown while the text of a deleted memory may still be on the disk. */
export function CleanupNote() {
  return (
    <Note>
      <p className="font-medium">The deleted text may still be on this computer</p>
      <p>
        The memory is deleted and the assistant cannot use it. Its text may stay in the database's side file until the
        next cleanup, usually because another program is reading the file. The app tries again after the next change,
        when it closes and when it starts.
      </p>
    </Note>
  );
}

/**
 * Text from people and attackers. React renders it as plain text, so markup in it never runs. It is kept
 * apart from the text around it, and hidden or direction-changing characters are replaced by a visible mark.
 */
export function SafeText({ children }: { children: string }) {
  return (
    <bdi>
      {pieces(children).map((piece, index) =>
        piece.hidden ? (
          <mark
            key={index}
            className="mx-0.5 inline-block max-w-full rounded border border-threat bg-threat-wash px-1 align-baseline font-mono text-sm leading-5 text-threat"
          >
            {piece.text}
          </mark>
        ) : (
          piece.text
        ),
      )}
    </bdi>
  );
}

export function MessageText({ children, clamp }: { children: string; clamp?: boolean }) {
  const hidden = pieces(children).reduce((sum, piece) => sum + piece.hidden, 0);
  return (
    <>
      <p className={"wrap-anywhere whitespace-pre-wrap " + (clamp ? "line-clamp-3" : "")}>
        <SafeText>{children}</SafeText>
      </p>
      {hidden > 0 && (
        <p className="mt-1 text-sm font-medium text-threat">
          {hidden === 1 ? "1 hidden character is" : `${count(hidden)} hidden characters are`} marked in this text.
        </p>
      )}
    </>
  );
}

export function Pager({
  total,
  offset,
  size,
  onMove,
  noun,
}: {
  total: number;
  offset: number;
  size: number;
  onMove: (offset: number) => void;
  /** Singular and plural. */
  noun: [string, string];
}) {
  return (
    <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
      <p aria-live="polite" className="text-sm text-soft tabular-nums">
        {total <= size && offset === 0
          ? `${count(total)} ${total === 1 ? noun[0] : noun[1]}`
          : `${count(offset + 1)} to ${count(Math.min(offset + size, total))} of ${count(total)} ${noun[1]}`}
      </p>
      {total > size && (
        <div className="flex gap-2">
          <Button icon={ChevronLeft} disabled={offset === 0} onClick={() => onMove(Math.max(0, offset - size))}>
            Previous
          </Button>
          <Button icon={ChevronRight} disabled={offset + size >= total} onClick={() => onMove(offset + size)}>
            Next
          </Button>
        </div>
      )}
    </div>
  );
}

/** Chooses the test set for every result below it. */
export function TestSetPicker({ value, onChange }: { value: TestSet; onChange: (set: TestSet) => void }) {
  return (
    <fieldset className="mb-6">
      <legend className="mb-1.5 text-sm font-medium">Test data</legend>
      <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
        <div className="flex gap-2">
          {TEST_SETS.map((set) => (
            <label
              key={set.id}
              className="flex min-h-10 cursor-pointer items-center rounded-lg border border-control px-4 text-sm font-medium hover:bg-raised has-checked:border-accent has-checked:bg-accent-wash has-checked:text-accent has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-accent"
            >
              <input
                type="radio"
                name="test-set"
                value={set.id}
                checked={value === set.id}
                onChange={() => onChange(set.id)}
                className="sr-only"
              />
              {set.label}
            </label>
          ))}
        </div>
        <p className="max-w-xl text-sm text-soft">{TEST_SETS.find((set) => set.id === value)?.note}</p>
      </div>
    </fieldset>
  );
}

/** One table value with its uncertainty: ± deviation over seeds, then the 95% interval. */
export function MeasureCell({ value, format }: { value: Measure | null; format: (v: number) => string }) {
  if (!value) return <span className="text-sm text-soft">{NOT_MEASURED}</span>;
  return (
    <>
      {format(value.mean)}
      {value.std !== null && <span className="block text-sm text-soft">±{format(value.std)}</span>}
      {value.low !== null && value.high !== null && (
        <span className="block text-sm text-soft">
          {format(value.low)} to {format(value.high)}
        </span>
      )}
    </>
  );
}

export const UNCERTAINTY_NOTE =
  "Below a number: ± is the standard deviation over seeds, and the range is the 95% bootstrap interval.";
