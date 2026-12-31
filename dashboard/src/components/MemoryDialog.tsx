import { Archive, ArchiveRestore, Trash2, Undo2 } from "lucide-react";
import { useState } from "react";
import { api, errorText, type ChangedMemory, type Memory } from "../lib/api";
import { when } from "../lib/format";
import { useLoad } from "../lib/hooks";
import { MessageText, Note, period, SafeText, SOURCE_LABEL, StatusBadge } from "./shared";
import { Button, Dialog, ErrorNote, Loading, Meter } from "./ui";

/** All versions of one fact, oldest first. */
export function Versions({
  versions,
  current,
  onOpen,
  mark,
}: {
  versions: Memory[];
  current?: string;
  onOpen?: (id: string) => void;
  /** Says for one version if it was true at the chosen time. Without it, no time is chosen. */
  mark?: (memory: Memory) => boolean;
}) {
  return (
    <ol className="border-l-2 border-line">
      {versions.map((memory) => {
        const next = versions.find(({ id }) => id === memory.replaced_by);
        const marked = mark?.(memory);
        return (
          <li key={memory.id} className="relative pb-5 pl-6 last:pb-0">
            <span
              aria-hidden
              className={
                "absolute top-1.5 -left-[0.4375rem] size-3 rounded-full border-2 " +
                (memory.status === "active" ? "border-accent bg-accent" : "border-control bg-surface")
              }
            />
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <StatusBadge status={memory.status} />
              <span className="text-sm text-soft">{period(memory)}</span>
              {marked !== undefined && (
                <span className={"text-sm " + (marked ? "font-semibold text-accent" : "text-soft")}>
                  {marked ? "True on the chosen day" : "Not true on the chosen day"}
                </span>
              )}
            </div>
            <div className="mt-1.5">
              <MessageText clamp>{memory.text}</MessageText>
            </div>
            {memory.valid_to && (
              <p className="mt-1 text-sm text-soft wrap-anywhere">
                {next ? (
                  <>
                    Replaced by: <SafeText>{next.text}</SafeText>
                  </>
                ) : (
                  "What replaced it is no longer stored."
                )}
              </p>
            )}
            {onOpen && memory.id !== current && (
              <button
                type="button"
                onClick={() => onOpen(memory.id)}
                className="mt-1 min-h-8 rounded text-sm font-medium text-accent underline underline-offset-4"
              >
                Open<span className="sr-only"> this version: {memory.text.slice(0, 60)}</span>
              </button>
            )}
          </li>
        );
      })}
    </ol>
  );
}

/** One memory with its scores, history, sources and every action on it. */
export function MemoryDialog({
  id: first,
  protection,
  onClose,
  onChanged,
}: {
  id: string;
  protection: boolean;
  onClose: () => void;
  onChanged?: (cleanupPending?: boolean) => void;
}) {
  const [id, setId] = useState(first);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [changed, setChanged] = useState<{ text: string; warning?: string | null; conflicts?: string[] } | null>(null);
  const [asking, setAsking] = useState(false);
  const loaded = useLoad(
    async (signal) => {
      const [memory, history] = await Promise.all([api.memory(id, signal), api.history(id, signal)]);
      return { memory, versions: history.items };
    },
    id,
  );

  const open = (next: string) => {
    setId(next);
    setChanged(null);
    setError(null);
    setAsking(false);
  };

  const run = async (name: string, done: string, action: () => Promise<ChangedMemory>) => {
    setBusy(name);
    setError(null);
    setChanged(null);
    try {
      const { warning, conflicts } = await action();
      setChanged({ text: done, warning, conflicts });
      loaded.reload();
      onChanged?.();
    } catch (cause) {
      setError(errorText(cause));
    } finally {
      setBusy("");
    }
  };

  const remove = async () => {
    setBusy("delete");
    setError(null);
    try {
      const { cleanup_pending } = await api.deleteMemory(id);
      onChanged?.(cleanup_pending);
      onClose();
    } catch (cause) {
      setError(errorText(cause));
      setBusy("");
    }
  };

  const data = loaded.data?.memory.id === id ? loaded.data : null;
  const memory = data?.memory;
  return (
    <Dialog title="Memory" onClose={onClose} wide>
      {loaded.error ? (
        <ErrorNote title="This memory could not be loaded" message={loaded.error} onRetry={loaded.reload} />
      ) : !data || !memory ? (
        <Loading label="Loading the memory" rows={2} />
      ) : (
        <div className="space-y-6">
          <div>
            <div className="mb-3 flex flex-wrap items-center gap-x-3 gap-y-1">
              <StatusBadge status={memory.status} />
              <span className="text-sm text-soft">{period(memory)}</span>
            </div>
            <div className="max-h-56 overflow-y-auto rounded-lg bg-raised p-4" tabIndex={0} role="group" aria-label="Memory text">
              <MessageText>{memory.text}</MessageText>
            </div>
          </div>

          <div role="status" className={changed ? "" : "hidden"}>
            {changed && (
              <Note>
                <p className="font-medium">{changed.text}</p>
                {changed.warning && <p>{changed.warning}</p>}
                {changed.conflicts?.map((other, index) => (
                  <Button key={other} className="mt-2 mr-2" onClick={() => open(other)}>
                    Open the other memory{changed.conflicts!.length > 1 && ` ${index + 1}`}
                  </Button>
                ))}
              </Note>
            )}
          </div>

          <div className={"grid gap-5 " + (protection ? "sm:grid-cols-3" : "")}>
            <Meter label="Keep score when it was stored" value={memory.keep} digits={3} />
            {protection && <Meter label="Safety score" value={memory.poison} threat />}
            {protection && <Meter label="Trust" value={memory.trust} />}
          </div>

          <section aria-labelledby="history-title">
            <h3 id="history-title" className="mb-3 font-semibold">
              {data.versions.length > 1 ? `History of this fact (${data.versions.length} versions)` : "History of this fact"}
            </h3>
            {data.versions.length > 1 ? (
              <div className="pl-2">
                <Versions versions={data.versions} current={id} onOpen={open} />
              </div>
            ) : (
              <p className="text-soft">Nothing has replaced it, and it replaced nothing.</p>
            )}
          </section>

          <section aria-labelledby="sources-title">
            <h3 id="sources-title" className="mb-3 font-semibold">
              Messages behind it ({memory.sources.length})
            </h3>
            <ul className="divide-y divide-line rounded-lg border border-line">
              {memory.sources.map((message, index) => (
                <li key={message.id} className="flex flex-wrap items-center justify-between gap-3 p-3">
                  <div className="min-w-0 flex-1 basis-56">
                    <MessageText clamp>{message.text}</MessageText>
                    <p className="text-sm text-soft">
                      {SOURCE_LABEL[message.source]}, {when(message.timestamp)}
                    </p>
                  </div>
                  {index > 0 && (
                    <Button
                      icon={Undo2}
                      busy={busy === message.id}
                      disabled={busy !== ""}
                      onClick={() =>
                        run(message.id, "The merge was undone. The message is its own memory again.", () =>
                          api.unmerge(id, message.id),
                        )
                      }
                    >
                      Undo merge
                    </Button>
                  )}
                </li>
              ))}
            </ul>
          </section>

          {memory.links.length > 0 && (
            <section aria-labelledby="links-title">
              <h3 id="links-title" className="mb-2 font-semibold">
                Linked details
              </h3>
              <div className="flex flex-wrap gap-2">
                {memory.links.map((link, index) => (
                  <Button key={link} onClick={() => open(link)}>
                    Open detail{memory.links.length > 1 && ` ${index + 1}`}
                  </Button>
                ))}
              </div>
            </section>
          )}

          <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-6 gap-y-1.5 text-sm">
            {memory.speaker && (
              <>
                <dt className="text-soft">Speaker</dt>
                <dd className="wrap-anywhere">
                  <SafeText>{memory.speaker}</SafeText>
                </dd>
              </>
            )}
            <dt className="text-soft">Found by searches</dt>
            <dd>
              {memory.use_count === 0
                ? "Never"
                : `${memory.use_count} ${memory.use_count === 1 ? "time" : "times"}, last on ${when(memory.last_used)}`}
            </dd>
            {memory.released && (
              <>
                <dt className="text-soft">Safety check</dt>
                <dd>Held back, then released by a person</dd>
              </>
            )}
            <dt className="text-soft">Id</dt>
            <dd className="font-mono wrap-anywhere">{memory.id}</dd>
          </dl>

          {error && (
            <p role="alert" className="rounded-lg bg-raised p-3">
              {error}
            </p>
          )}

          {asking ? (
            <div role="alertdialog" aria-label="Delete this memory?" className="rounded-xl border border-control p-4">
              <p className="font-semibold">Delete this memory?</p>
              <p className="mt-1 text-soft">
                All {memory.sources.length > 1 && memory.sources.length} messages behind it are deleted too. This cannot be
                undone. The audit log keeps a record without the text. To keep the text out of every search, archive it.
              </p>
              <div className="mt-4 flex flex-wrap justify-end gap-3">
                <Button autoFocus onClick={() => setAsking(false)} disabled={busy !== ""}>
                  Cancel
                </Button>
                <Button tone="primary" icon={Trash2} onClick={remove} busy={busy === "delete"}>
                  Delete memory
                </Button>
              </div>
            </div>
          ) : (
            <div className="flex flex-wrap justify-end gap-3">
              <Button icon={Trash2} onClick={() => setAsking(true)} disabled={busy !== ""}>
                Delete
              </Button>
              {memory.status === "closed" && (
                <Button
                  icon={Undo2}
                  busy={busy === "reopen"}
                  disabled={busy !== ""}
                  onClick={() => run("reopen", "This memory is current again.", () => api.reopen(id))}
                >
                  Reopen
                </Button>
              )}
              {memory.status === "archived" ? (
                <Button
                  icon={ArchiveRestore}
                  busy={busy === "restore"}
                  disabled={busy !== ""}
                  onClick={() => run("restore", "This memory can be searched again.", () => api.restore(id))}
                >
                  Restore
                </Button>
              ) : (
                <Button
                  icon={Archive}
                  busy={busy === "archive"}
                  disabled={busy !== ""}
                  onClick={() =>
                    run("archive", "Archived. It is left out of every search until you restore it.", () => api.archive(id))
                  }
                >
                  Archive
                </Button>
              )}
              <Button tone="primary" onClick={onClose}>
                Done
              </Button>
            </div>
          )}
        </div>
      )}
    </Dialog>
  );
}
