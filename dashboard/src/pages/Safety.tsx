import { Check, Copy, Link2, ScrollText, ShieldAlert, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { HeldBack } from "../components/HeldBack";
import { Pager, SafeText } from "../components/shared";
import { Button, Empty, ErrorNote, Field, Loading, PageHeader, Panel, SectionTitle, TextInput } from "../components/ui";
import { api, errorText, type AuditEntry, type MemoryProblem, type SchemaProblem, type VerifyResult } from "../lib/api";
import { describe, summary } from "../lib/events";
import { count, when } from "../lib/format";
import { useLoad } from "../lib/hooks";

const PAGE = 25;

function CopyButton({ value }: { value: string }) {
  const [state, setState] = useState<"idle" | "copied" | "failed">("idle");
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(value);
      setState("copied");
    } catch {
      setState("failed");
    }
  };
  return (
    <Button icon={state === "copied" ? Check : Copy} onClick={copy}>
      <span aria-live="polite">
        {state === "copied" ? "Copied" : state === "failed" ? "Copy failed, select it by hand" : "Copy hash"}
      </span>
    </Button>
  );
}

const PROBLEMS: Record<MemoryProblem["problem"], string> = {
  changed: "The content was changed",
  moved: "Moved into or out of the held messages",
  added: "Added without a log entry",
  missing: "Removed without a log entry",
  old_format: "Saved by an older version, cannot be checked",
};

const SCHEMA_PROBLEMS: Record<SchemaProblem["problem"], (part: string) => string> = {
  added: (part) => `The database contains ${/^[aeiou]/.test(part) ? "an" : "a"} ${part} that this app did not create`,
  changed: (part) => `The database ${part} differs from the one this app created`,
  missing: (part) => `The database ${part} of this app is missing`,
};

/** Names come from the database file, so an attacker may have chosen them. */
function ProblemList({ label, items }: { label: string; items: { name: string; text: string }[] }) {
  if (items.length === 0) return null;
  return (
    <ul tabIndex={0} aria-label={label} className="mt-3 max-h-64 space-y-2 overflow-y-auto">
      {items.map(({ name, text }) => (
        <li key={`${text} ${name}`} className="text-sm">
          <span className="font-medium">{text}</span>
          <span className="block font-mono wrap-anywhere">
            <SafeText>{name}</SafeText>
          </span>
        </li>
      ))}
    </ul>
  );
}

function titleOf(parts: number, memories: number, old: number): string {
  if (parts > 0) return "The database was changed outside this app";
  if (memories > 0) return "Memories were changed outside this app";
  return old > 0 ? "Some memories cannot be checked" : "The audit log was changed";
}

/** What the check found: a title and one sentence for each part of the answer. */
function explain(result: VerifyResult): { title: string; lines: string[] } {
  if (result.ok)
    return {
      title: "The chain is intact",
      lines: [`All ${count(result.length)} entries match their hashes, and the memories match the log.`],
    };
  const old = result.memory_problems.filter(({ problem }) => problem === "old_format").length;
  const memories = result.memory_problems.length - old;
  const parts = result.schema_problems.length;
  const lines: string[] = [];
  if (parts > 0)
    lines.push(
      `${parts === 1 ? "1 part" : `${count(parts)} parts`} of the database file should not be there, or differ from what this app created.`,
    );
  // The server ends its reason with the database parts, which are listed below as separate names.
  const reason = result.reason.split(/(?:; )?the structure of the database was changed/)[0];
  if (memories > 0)
    lines.push(
      `The log itself is intact, but ${memories === 1 ? "1 memory does" : `${count(memories)} memories do`} not match it.`,
    );
  if (old > 0)
    lines.push(
      `${old === 1 ? "1 memory was" : `${count(old)} memories were`} saved by an older version, so the log has nothing to compare ${old === 1 ? "it" : "them"} with. This does not mean that ${old === 1 ? "it was" : "they were"} changed.`,
    );
  if (memories + old > 0) return { title: titleOf(parts, memories, old), lines };
  if (reason) {
    const place = result.first_bad_index === null ? "Problem" : `First problem at entry ${result.first_bad_index}`;
    lines.push(`${place}: ${reason}.`, "The memories were not compared with the log, because the log must be good first.");
  } else lines.push("The log and the memories match each other.");
  return { title: titleOf(parts, memories, old), lines };
}

function Verdict({ result }: { result: VerifyResult }) {
  const Icon = result.ok ? ShieldCheck : ShieldAlert;
  const { title, lines } = explain(result);
  // Red is only for signs of tampering. A memory in an old format is not one.
  const harmless = result.schema_problems.length === 0 && result.memory_problems.length > 0 &&
    result.memory_problems.every(({ problem }) => problem === "old_format");
  const wash = result.ok ? "bg-accent-wash" : harmless ? "bg-raised" : "bg-threat-wash";
  const ink = result.ok ? "text-accent" : harmless ? "text-soft" : "text-threat";
  return (
    <div className={"flex items-start gap-3 rounded-lg p-4 " + wash}>
      <Icon aria-hidden className={"mt-0.5 size-6 shrink-0 " + ink} />
      <div className="min-w-0">
        <p className="font-semibold">{title}</p>
        {lines.map((line) => (
          <p key={line}>{line}</p>
        ))}
        <ProblemList
          label="Parts of the database that do not belong to this app"
          items={result.schema_problems.map(({ type, name, problem }) => ({
            name,
            text: SCHEMA_PROBLEMS[problem](type),
          }))}
        />
        <ProblemList
          label="Memories that do not match the log or cannot be checked"
          items={result.memory_problems.map(({ id, problem }) => ({ name: id, text: PROBLEMS[problem] }))}
        />
      </div>
    </div>
  );
}

function Entry({ entry, bad }: { entry: AuditEntry; bad: boolean }) {
  const { label, icon: Icon, threat } = describe(entry.event);
  const line = summary(entry.event, entry.payload);
  return (
    <li className={bad ? "bg-threat-wash" : undefined}>
      <details>
        <summary className="grid list-none grid-cols-[2.5rem_1rem_minmax(0,1fr)] items-start gap-x-3 px-4 py-3.5 -outline-offset-2 hover:bg-raised sm:px-5 lg:grid-cols-[3rem_1rem_minmax(0,1fr)_auto_7rem] lg:gap-x-4 [&::-webkit-details-marker]:hidden">
          <span className="text-sm leading-6 text-soft tabular-nums">{entry.index}</span>
          <Icon aria-hidden className={"mt-1 size-4 " + (threat || bad ? "text-threat" : "text-soft")} />
          <span className="min-w-0">
            <span className="font-medium">{label}</span>
            {bad && <strong className="ml-3 font-semibold text-threat">Chain breaks here</strong>}
            {line && <span className="block text-sm text-soft lg:ml-4 lg:inline"><SafeText>{line}</SafeText></span>}
          </span>
          <time dateTime={entry.time} className="col-start-3 text-sm leading-6 text-soft lg:col-start-4">
            {when(entry.time)}
          </time>
          <span className="hidden text-right font-mono text-sm leading-6 text-soft lg:block">
            {entry.hash.slice(0, 10)}
          </span>
        </summary>
        <dl className="grid gap-x-6 gap-y-1 border-t border-line px-4 py-4 text-sm sm:px-5 lg:grid-cols-[8rem_minmax(0,1fr)] lg:gap-y-2">
          <dt className="text-soft">Hash</dt>
          <dd className="font-mono wrap-anywhere">{entry.hash}</dd>
          <dt className="text-soft">Previous hash</dt>
          <dd className="font-mono wrap-anywhere">{entry.prev_hash}</dd>
          {Object.entries(entry.payload).map(([key, value]) => (
            <div key={key} className="contents">
              <dt className="text-soft">{key.replaceAll("_", " ")}</dt>
              <dd className="font-mono wrap-anywhere"><SafeText>{typeof value === "string" ? value : JSON.stringify(value)}</SafeText></dd>
            </div>
          ))}
        </dl>
      </details>
    </li>
  );
}

export default function Safety() {
  const [offset, setOffset] = useState(0);
  const [noted, setNoted] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<VerifyResult | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const log = useLoad((signal) => api.audit(PAGE, offset, signal), String(offset));
  const saved = noted.trim().toLowerCase();
  const valid = saved === "" || /^[0-9a-f]{64}$/.test(saved);

  const verify = async () => {
    setBusy(true);
    setFailure(null);
    try {
      setResult(await api.verify(saved || undefined));
      log.reload();
    } catch (cause) {
      setResult(null);
      setFailure(errorText(cause));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PageHeader
        title="Safety"
        lead="An extra page, not needed for daily use. Check that nobody changed the stored memories outside this app."
      />

      <SectionTitle note="Every change and every search is written to a log. Each entry holds the hash of the one before it, so a later edit breaks the chain. The check also compares the memories and the database with the log.">
        Audit log
      </SectionTitle>
      <Panel className="mb-6 grid gap-x-10 gap-y-6 p-6 lg:grid-cols-2">
        <div className="min-w-0 space-y-4">
          <Field
            label="Hash you saved earlier (optional)"
            hint={
              valid
                ? "Someone who can rewrite the whole file could rebuild the chain. A hash saved somewhere else reveals that."
                : "A hash has 64 characters, using 0 to 9 and a to f."
            }
          >
            <TextInput
              value={noted}
              spellCheck={false}
              autoComplete="off"
              aria-invalid={!valid}
              onChange={(event) => setNoted(event.target.value)}
              className="font-mono text-sm"
            />
          </Field>
          <Button tone="primary" icon={Link2} onClick={verify} busy={busy} disabled={!valid}>
            Check the log
          </Button>
          <div role="status">{result && <Verdict result={result} />}</div>
          {failure && <ErrorNote title="The chain could not be checked" message={failure} />}
        </div>
        <div className="min-w-0">
          <p className="text-sm font-medium">Latest hash</p>
          <p className="mt-1.5 min-h-10 rounded-lg bg-raised p-3 font-mono text-sm wrap-anywhere">
            {log.data ? log.data.head_hash : log.error ? "Not available" : "Loading"}
          </p>
          {log.data && (
            <div className="mt-3 flex flex-wrap items-center gap-3">
              <CopyButton key={log.data.head_hash} value={log.data.head_hash} />
              <span className="text-sm text-soft">Keep a copy outside this computer.</span>
            </div>
          )}
        </div>
      </Panel>

      {log.error ? (
        <ErrorNote title="The audit log could not be loaded" message={log.error} onRetry={log.reload} />
      ) : !log.data ? (
        <Loading label="Loading the audit log" />
      ) : log.data.total === 0 ? (
        <Empty icon={ScrollText} title="No events yet">
          The first entry appears when a message is checked or the memory is searched.
        </Empty>
      ) : (
        <>
          <Panel busy={log.loading} className="overflow-hidden">
            <ol className="divide-y divide-line">
              {log.data.items.map((entry) => (
                <Entry
                  key={entry.index}
                  entry={entry}
                  bad={result?.ok === false && result.first_bad_index === entry.index}
                />
              ))}
            </ol>
          </Panel>
          <Pager total={log.data.total} offset={offset} size={PAGE} onMove={setOffset} noun={["entry", "entries"]} />
        </>
      )}

      <div className="mt-12">
        <HeldBack />
      </div>
    </>
  );
}
