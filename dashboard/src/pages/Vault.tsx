import { Archive, Hourglass, MessageSquarePlus, SearchX } from "lucide-react";
import { useState, type FormEvent } from "react";
import { MemoryDialog } from "../components/MemoryDialog";
import { CleanupNote, DecisionDetails, MessageText, Pager, period, SOURCE_LABEL, StatusBadge } from "../components/shared";
import {
  Button,
  Confirm,
  Dialog,
  Empty,
  ErrorNote,
  Field,
  Loading,
  Meter,
  PageHeader,
  Panel,
  Select,
  TextArea,
  TextInput,
} from "../components/ui";
import { api, errorText, type IngestResult, type Memory, type Sort, type Source, type Status } from "../lib/api";
import { count, when } from "../lib/format";
import { visible } from "../lib/hidden";
import { useDebounced, useLoad } from "../lib/hooks";

const PAGE = 20;
const SORTS: Partial<Record<Sort, string>> = {
  newest: "Newest first",
  oldest: "Oldest first",
  keep: "Highest keep score",
};
const STATUSES = { active: "Current", closed: "Closed", archived: "Archived", all: "All" };
type StatusFilter = keyof typeof STATUSES;

function AddMessage({ onClose, onAdded }: { onClose: () => void; onAdded: () => void }) {
  const [text, setText] = useState("");
  const [source, setSource] = useState<Source>("user");
  const [said, setSaid] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<IngestResult | null>(null);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      setResult(await api.addMessage(text.trim(), source, said ? new Date(said).toISOString() : undefined));
      setText((now) => (now === text ? "" : now));
      onAdded();
    } catch (cause) {
      setError(errorText(cause));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Dialog title="Add a message" onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        <Field label="Message" hint="The model decides if it is worth remembering.">
          <TextArea rows={4} maxLength={4000} value={text} onChange={(event) => setText(event.target.value)} />
        </Field>
        <Field label="Where it comes from">
          <Select value={source} onChange={(event) => setSource(event.target.value as Source)}>
            {Object.entries(SOURCE_LABEL).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="When it was said (optional)" hint="Empty means now. An earlier time puts it into its place in the past.">
          <TextInput type="datetime-local" value={said} onChange={(event) => setSaid(event.target.value)} />
        </Field>
        <div aria-live="polite">
          {error && <p className="rounded-lg bg-raised p-3 text-sm">{error}</p>}
          {result && (
            <div className="rounded-lg border border-line p-4">
              <DecisionDetails result={result} />
            </div>
          )}
        </div>
        <div className="flex justify-end gap-3">
          <Button onClick={onClose}>Close</Button>
          <Button type="submit" tone="primary" disabled={!text.trim()} busy={busy}>
            Check message
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

/** Shows what would be archived, and archives it only after a click. */
function Forget({ onClose, onDone }: { onClose: () => void; onDone: () => void }) {
  const found = useLoad(() => api.forget(false));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const items: Memory[] = found.data?.items ?? [];

  const apply = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.forget(true);
      onDone();
      onClose();
    } catch (cause) {
      setError(errorText(cause));
      setBusy(false);
    }
  };

  if (found.data && items.length > 0)
    return (
      <Confirm
        title={`Archive ${count(items.length)} old ${items.length === 1 ? "memory" : "memories"}?`}
        action="Archive them"
        busy={busy}
        error={error}
        onConfirm={apply}
        onClose={onClose}
      >
        <p>They are old, no search has used them for a long time, and their keep score is low. You can restore them.</p>
        <ul tabIndex={0} aria-label="Memories to archive" className="mt-3 max-h-60 space-y-2 overflow-y-auto text-ink">
          {items.map((memory) => (
            <li key={memory.id}>
              <MessageText clamp>{memory.text}</MessageText>
            </li>
          ))}
        </ul>
      </Confirm>
    );
  return (
    <Dialog title="Old memories" onClose={onClose}>
      {found.error ? (
        <ErrorNote title="The check did not work" message={found.error} onRetry={found.reload} />
      ) : !found.data ? (
        <Loading label="Looking for old memories" rows={1} />
      ) : (
        <p>There is nothing to archive. Only memories that are old, unused and have a low keep score are chosen.</p>
      )}
      <div className="mt-6 flex justify-end">
        <Button onClick={onClose}>Close</Button>
      </div>
    </Dialog>
  );
}

export default function Vault() {
  const [search, setSearch] = useState("");
  const [source, setSource] = useState<Source | "">("");
  const [sort, setSort] = useState<Sort>("newest");
  const [offset, setOffset] = useState(0);
  const [status, setStatus] = useState<StatusFilter>("active");
  const [open, setOpen] = useState<string | null>(null);
  const [forgetting, setForgetting] = useState(false);
  const [adding, setAdding] = useState(false);
  const q = useDebounced(search.trim());

  const list = useLoad(
    (signal) => api.memories({ q, source: source || undefined, sort, status: status satisfies Status | "all", limit: PAGE, offset }, signal),
    JSON.stringify([q, source, sort, status, offset]),
  );
  const filtered = Boolean(q || source);
  const stats = useLoad(api.stats);
  const [pending, setPending] = useState<boolean | null>(null); // the answer to the last deletion
  const cleaning = pending ?? stats.data?.cleanup_pending ?? false;

  const protection = stats.data?.protection ?? false;
  const sorts = protection ? { ...SORTS, poison: "Highest safety score", trust: "Highest trust" } : SORTS;

  const refresh = (cleanup?: boolean) => {
    if (list.data?.items.length === 1 && offset > 0) setOffset(Math.max(0, offset - PAGE));
    else list.reload();
    stats.reload();
    setPending(cleanup ?? null);
  };

  return (
    <>
      <PageHeader
        title="Memory Vault"
        lead="Everything the assistant remembers. Open a memory to see its history, undo a decision, archive it or delete it."
        action={
          <div className="flex flex-wrap gap-3">
            {stats.data?.forgetting && (
              <Button icon={Hourglass} onClick={() => setForgetting(true)}>
                Find old memories
              </Button>
            )}
            <Button tone="primary" icon={MessageSquarePlus} onClick={() => setAdding(true)}>
              Add a message
            </Button>
          </div>
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-3 lg:grid-cols-[minmax(0,1fr)_11rem_11rem_12rem]">
        <div className="sm:col-span-3 lg:col-span-1">
          <Field label="Search">
            <TextInput
              type="search"
              maxLength={200}
              value={search}
              onChange={(event) => {
                setSearch(event.target.value);
                setOffset(0);
              }}
            />
          </Field>
        </div>
        <Field label="Status">
          <Select
            value={status}
            onChange={(event) => {
              setStatus(event.target.value as StatusFilter);
              setOffset(0);
            }}
          >
            {(Object.keys(STATUSES) as StatusFilter[]).map((value) => (
              <option key={value} value={value}>
                {STATUSES[value]}
                {stats.data && value !== "all" && ` (${count(stats.data[value === "active" ? "memories" : value])})`}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Source">
          <Select
            value={source}
            onChange={(event) => {
              setSource(event.target.value as Source | "");
              setOffset(0);
            }}
          >
            <option value="">All sources</option>
            {Object.entries(SOURCE_LABEL).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Order">
          <Select
            value={sort}
            onChange={(event) => {
              setSort(event.target.value as Sort);
              setOffset(0);
            }}
          >
            {Object.entries(sorts).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </Select>
        </Field>
      </div>

      <div role="status" className={cleaning ? "mb-6" : undefined}>
        {cleaning && <CleanupNote />}
      </div>

      {list.error ? (
        <ErrorNote title="The memories could not be loaded" message={list.error} onRetry={list.reload} />
      ) : !list.data ? (
        <Loading label="Loading memories" />
      ) : list.data.total === 0 ? (
        filtered ? (
          <Empty icon={SearchX} title="No memory matches">
            Try fewer words, or choose all sources and another status.
          </Empty>
        ) : status === "closed" || status === "archived" ? (
          <Empty icon={Archive} title={`There are no ${status} memories`}>
            {status === "closed"
              ? "A memory is closed when a newer message replaces it."
              : "Archived memories are left out of every search and can be restored."}
          </Empty>
        ) : (
          <Empty icon={Archive} title="There are no current memories">
            Memories appear here after you chat, or when you add a message.
          </Empty>
        )
      ) : (
        <>
          <Panel busy={list.loading}>
            <ul className="divide-y divide-line">
              {list.data.items.map((memory) => (
                <li
                  key={memory.id}
                  className="grid gap-x-8 gap-y-4 p-5 lg:grid-cols-[minmax(0,1fr)_auto_auto] lg:items-center"
                >
                  <div className="min-w-0">
                    <MessageText clamp>{memory.text}</MessageText>
                    <p className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-soft">
                      <StatusBadge status={memory.status} />
                      <span>{period(memory)}</span>
                      <span>
                        {SOURCE_LABEL[memory.source]}, {when(memory.timestamp)}
                      </span>
                      {memory.sources.length > 1 && <span>{memory.sources.length} messages merged</span>}
                      {memory.links.length > 0 && (
                        <span>
                          {memory.links.length} linked {memory.links.length === 1 ? "detail" : "details"}
                        </span>
                      )}
                    </p>
                  </div>
                  <div className={"grid gap-4 " + (protection ? "grid-cols-3 lg:w-72" : "lg:w-28")}>
                    <Meter label="Keep" value={memory.keep} />
                    {protection && <Meter label="Safety" value={memory.poison} threat />}
                    {protection && <Meter label="Trust" value={memory.trust} />}
                  </div>
                  <Button
                    onClick={() => setOpen(memory.id)}
                    aria-label={`Open memory: ${visible(memory.text).slice(0, 60)}`}
                    className="justify-self-start"
                  >
                    Open
                  </Button>
                </li>
              ))}
            </ul>
          </Panel>
          <Pager total={list.data.total} offset={offset} size={PAGE} onMove={setOffset} noun={["memory", "memories"]} />
        </>
      )}

      {adding && <AddMessage onClose={() => setAdding(false)} onAdded={() => refresh()} />}
      {forgetting && <Forget onClose={() => setForgetting(false)} onDone={() => refresh()} />}
      {open && (
        <MemoryDialog id={open} protection={protection} onClose={() => setOpen(null)} onChanged={refresh} />
      )}
    </>
  );
}
