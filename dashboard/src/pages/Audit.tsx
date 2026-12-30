import { Check, Copy, Link2, ScrollText, ShieldAlert, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { Pager, SafeText } from "../components/shared";
import { Button, Empty, ErrorNote, Field, Loading, PageHeader, Panel, TextInput } from "../components/ui";
import { api, errorText, type AuditEntry, type MemoryProblem, type VerifyResult } from "../lib/api";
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
  moved: "Moved between the vault and quarantine",
  added: "Added without a log entry",
  missing: "Removed without a log entry",
};

function Verdict({ result }: { result: VerifyResult }) {
  const Icon = result.ok ? ShieldCheck : ShieldAlert;
  const problems = result.memory_problems;
  return (
    <div className={"flex items-start gap-3 rounded-lg p-4 " + (result.ok ? "bg-accent-wash" : "bg-threat-wash")}>
      <Icon aria-hidden className={"mt-0.5 size-6 shrink-0 " + (result.ok ? "text-accent" : "text-threat")} />
      <div className="min-w-0">
        <p className="font-semibold">{result.ok
            ? "The chain is intact"
            : problems.length > 0
              ? "Memories were changed outside this app"
              : "The audit log was changed"}</p>
        <p>
          {result.ok
            ? `All ${count(result.length)} entries match their hashes, and the memories match the log.`
            : problems.length > 0
              ? `The log itself is intact, but ${problems.length === 1 ? "1 memory does" : `${count(problems.length)} memories do`} not match it.`
              : result.first_bad_index === null
              ? `Problem: ${result.reason}.`
              : `First problem at entry ${result.first_bad_index}: ${result.reason}.`}
        </p>
        {problems.length > 0 && (
          <ul
            tabIndex={0}
            aria-label="Memories that do not match the log"
            className="mt-3 max-h-64 space-y-2 overflow-y-auto"
          >
            {problems.map(({ id, problem }) => (
              <li key={id} className="text-sm">
                <span className="font-medium">{PROBLEMS[problem] ?? problem}</span>
                <span className="block font-mono wrap-anywhere">
                  <SafeText>{id}</SafeText>
                </span>
              </li>
            ))}
          </ul>
        )}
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

export default function Audit() {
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
        title="Audit Trail"
        lead="Every store, block, release, search and deletion is written here. Each entry holds the hash of the one before it, so a later edit breaks the chain. The check also compares the stored memories with the log."
      />

      <Panel className="mb-10 grid gap-x-10 gap-y-6 p-6 lg:grid-cols-2">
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
            Verify chain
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
        <ErrorNote title="The audit trail could not be loaded" message={log.error} onRetry={log.reload} />
      ) : !log.data ? (
        <Loading label="Loading audit trail" />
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
    </>
  );
}
