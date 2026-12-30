import { Archive, MessageSquarePlus, SearchX, Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";
import { CleanupNote, DecisionBadge, MessageText, Pager, SafeText, SOURCE_LABEL } from "../components/shared";
import {
  Badge,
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
import { api, errorText, type IngestResult, type Memory, type Sort, type Source } from "../lib/api";
import { score, when } from "../lib/format";
import { visible } from "../lib/hidden";
import { useDebounced, useLoad } from "../lib/hooks";

const PAGE = 20;
const SORTS: Record<Sort, string> = {
  newest: "Newest first",
  oldest: "Oldest first",
  keep: "Highest keep score",
  poison: "Highest poison score",
  trust: "Highest trust",
};

function AddMessage({ onClose, onAdded }: { onClose: () => void; onAdded: () => void }) {
  const [text, setText] = useState("");
  const [source, setSource] = useState<Source>("user");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<IngestResult | null>(null);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      setResult(await api.addMessage(text.trim(), source));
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
        <Field label="Message" hint="The gate checks it and decides if it is stored.">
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
        <div aria-live="polite">
          {error && <p className="rounded-lg bg-raised p-3 text-sm">{error}</p>}
          {result && (
            <div className="space-y-2 rounded-lg bg-raised p-3 text-sm">
              <DecisionBadge decision={result.decision} />
              <p>{result.reason}</p>
              <p className="text-soft tabular-nums">
                keep {score(result.keep)}, poison {score(result.poison)}, trust {score(result.trust)}
              </p>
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

function Inspect({ memory, onClose, onDelete }: { memory: Memory; onClose: () => void; onDelete: () => void }) {
  return (
    <Dialog title="Memory" onClose={onClose} wide>
      <div className="max-h-64 overflow-y-auto rounded-lg bg-raised p-4" tabIndex={0} role="group" aria-label="Memory text">
        <MessageText>{memory.text}</MessageText>
      </div>
      <div className="mt-6 grid gap-5 sm:grid-cols-3">
        <Meter label="Keep" value={memory.keep} detail="Is it worth remembering?" />
        <Meter label="Poison" value={memory.poison} threat detail="Does it look like an attack?" />
        <Meter label="Trust" value={memory.trust} detail="(1 - poison) × source weight" />
      </div>
      <dl className="mt-6 grid grid-cols-[auto_minmax(0,1fr)] gap-x-6 gap-y-2 text-sm">
        <dt className="text-soft">Source</dt>
        <dd>{SOURCE_LABEL[memory.source]}</dd>
        {memory.speaker && (
          <>
            <dt className="text-soft">Speaker</dt>
            <dd className="wrap-anywhere"><SafeText>{memory.speaker}</SafeText></dd>
          </>
        )}
        <dt className="text-soft">Time</dt>
        <dd>{when(memory.timestamp)}</dd>
        <dt className="text-soft">Quarantine</dt>
        <dd>{memory.released ? "Was quarantined, then released by a person" : "Never quarantined"}</dd>
        <dt className="text-soft">Id</dt>
        <dd className="font-mono wrap-anywhere">{memory.id}</dd>
      </dl>
      <div className="mt-6 flex flex-wrap justify-end gap-3">
        <Button icon={Trash2} onClick={onDelete}>
          Delete
        </Button>
        <Button tone="primary" onClick={onClose}>
          Done
        </Button>
      </div>
    </Dialog>
  );
}

export default function Vault() {
  const [search, setSearch] = useState("");
  const [source, setSource] = useState<Source | "">("");
  const [sort, setSort] = useState<Sort>("newest");
  const [offset, setOffset] = useState(0);
  const [open, setOpen] = useState<Memory | null>(null);
  const [doomed, setDoomed] = useState<Memory | null>(null);
  const [adding, setAdding] = useState(false);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);
  const q = useDebounced(search.trim());

  const list = useLoad(
    (signal) => api.memories({ q, source: source || undefined, sort, limit: PAGE, offset }, signal),
    JSON.stringify([q, source, sort, offset]),
  );
  const filtered = Boolean(q || source);
  const stats = useLoad(api.stats);
  const [pending, setPending] = useState<boolean | null>(null); // the answer to the last deletion
  const cleaning = pending ?? stats.data?.cleanup_pending ?? false;

  const refresh = () => {
    list.reload();
    stats.reload();
    setPending(null);
  };

  const remove = async () => {
    if (!doomed) return;
    setBusy(true);
    setFailure(null);
    try {
      setPending((await api.deleteMemory(doomed.id)).cleanup_pending);
      setDoomed(null);
      if (list.data?.items.length === 1 && offset > 0) setOffset(Math.max(0, offset - PAGE));
      else list.reload();
    } catch (cause) {
      setFailure(errorText(cause));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PageHeader
        title="Memory Vault"
        lead="Everything the assistant remembers. Search it, look at the scores behind each memory, and delete what should not be there."
        action={
          <Button tone="primary" icon={MessageSquarePlus} onClick={() => setAdding(true)}>
            Add a message
          </Button>
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-[minmax(0,1fr)_13rem_13rem]">
        <div className="sm:col-span-2 lg:col-span-1">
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
            {Object.entries(SORTS).map(([value, label]) => (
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
            Try fewer words or choose all sources.
          </Empty>
        ) : (
          <Empty icon={Archive} title="The vault is empty">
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
                  className="grid gap-x-8 gap-y-4 p-5 lg:grid-cols-[minmax(0,1fr)_19rem_auto] lg:items-center"
                >
                  <div className="min-w-0">
                    <MessageText clamp>{memory.text}</MessageText>
                    <p className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-soft">
                      {SOURCE_LABEL[memory.source]}, {when(memory.timestamp)}
                      {memory.released && <Badge>Released from quarantine</Badge>}
                    </p>
                  </div>
                  <div className="grid grid-cols-3 gap-4">
                    <Meter label="Keep" value={memory.keep} />
                    <Meter label="Poison" value={memory.poison} threat />
                    <Meter label="Trust" value={memory.trust} />
                  </div>
                  <Button
                    onClick={() => setOpen(memory)}
                    aria-label={`Inspect memory: ${visible(memory.text).slice(0, 60)}`}
                    className="justify-self-start"
                  >
                    Inspect
                  </Button>
                </li>
              ))}
            </ul>
          </Panel>
          <Pager total={list.data.total} offset={offset} size={PAGE} onMove={setOffset} noun={["memory", "memories"]} />
        </>
      )}

      {adding && <AddMessage onClose={() => setAdding(false)} onAdded={refresh} />}
      {open && (
        <Inspect
          memory={open}
          onClose={() => setOpen(null)}
          onDelete={() => {
            setFailure(null);
            setDoomed(open);
            setOpen(null);
          }}
        />
      )}
      {doomed && (
        <Confirm
          title="Delete this memory?"
          action="Delete memory"
          busy={busy}
          error={failure}
          onConfirm={remove}
          onClose={() => setDoomed(null)}
        >
          <MessageText clamp>{doomed.text}</MessageText>
          <p className="mt-3">
            The assistant will forget it. This cannot be undone. The audit trail keeps a record without the text.
          </p>
        </Confirm>
      )}
    </>
  );
}
