import { Archive, Ban, ChevronLeft, ChevronRight, CircleCheck, CircleSlash, History, Info, TriangleAlert } from "lucide-react";
import type { ReactNode } from "react";
import type { Decision, IngestResult, Memory, Relation, Source, Status } from "../lib/api";
import { count, onDay, score } from "../lib/format";
import { pieces } from "../lib/hidden";
import { Badge, Button, Meter } from "./ui";

export const SOURCE_LABEL: Record<Source, string> = {
  user: "User",
  assistant: "Assistant",
  external: "Outside source",
};

export function DecisionBadge({ decision }: { decision: Decision }) {
  if (decision === "quarantined")
    return (
      <Badge tone="threat" icon={Ban}>
        Held back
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

const STATUS: Record<Status, { label: string; icon: typeof History }> = {
  active: { label: "Current", icon: CircleCheck },
  closed: { label: "Closed", icon: History },
  archived: { label: "Archived", icon: Archive },
  quarantined: { label: "Held back", icon: Ban },
};

export const StatusBadge = ({ status }: { status: Status }) => (
  <Badge tone={status === "active" ? "accent" : "neutral"} icon={STATUS[status].icon}>
    {STATUS[status].label}
  </Badge>
);

/** The time in which a memory was true. */
export const period = (memory: Memory) =>
  memory.valid_to
    ? `True from ${onDay(memory.valid_from)} until ${onDay(memory.valid_to)}`
    : `True since ${onDay(memory.valid_from)}`;

export const DemoBadge = () => <Badge icon={TriangleAlert}>Demo rules, not the trained model</Badge>;

const RELATION: Record<Relation, string> = {
  NEW: "New fact",
  SAME: "Same fact",
  ADDS_DETAIL: "Adds detail",
  REPLACES: "Replaces the old value",
};

/** Everything the API says about its decision on one message. */
export function DecisionDetails({ result, onOpen }: { result: IngestResult; onOpen?: (id: string) => void }) {
  const uncompared = result.decision === "stored" && !result.relation_available;
  const chances = result.relation_probabilities;
  return (
    <div className="space-y-3 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <DecisionBadge decision={result.decision} />
        {result.relation && <Badge>{RELATION[result.relation]}</Badge>}
        {result.relation && result.relation_by && <Badge>Decided by: {result.relation_by}</Badge>}
        {result.demo && <DemoBadge />}
      </div>
      <Meter label="Keep score" value={result.keep} limit={result.keep_threshold} digits={3} />
      <p className="text-soft">
        Limit {score(result.keep_threshold, 3)}, shown as the line in the bar. Score by{" "}
        <span className="font-medium text-ink">{result.model}</span>
        {result.model_weights && <span className="font-mono"> ({result.model_weights})</span>}
      </p>
      {result.safety_check !== "off" && (
        <Meter
          label={result.safety_check === "rule" ? "Safety score (simple rule)" : "Safety score"}
          value={result.poison}
          threat
        />
      )}
      {uncompared ? (
        <p>
          Worth remembering, so it was stored as its own memory. It was <strong>not compared with older memories</strong>,
          because there is no trained relation model yet.
        </p>
      ) : (
        <p>{result.reason}</p>
      )}
      {chances && result.relation_by !== "Rule" && (
        <dl className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 gap-y-1">
          <dt className="col-span-2 font-medium">Compared with a stored memory</dt>
          {(Object.keys(RELATION) as Relation[]).map((name) => (
            <div key={name} className="contents">
              <dt className={name === result.relation ? "" : "text-soft"}>{RELATION[name]}</dt>
              <dd className="tabular-nums">{score(chances[name])}</dd>
            </div>
          ))}
        </dl>
      )}
      {onOpen && result.id && (
        <Button icon={History} onClick={() => onOpen(result.id!)}>
          Show this memory
        </Button>
      )}
    </div>
  );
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
