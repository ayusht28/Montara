import { History, SearchX } from "lucide-react";
import { useState, type FormEvent } from "react";
import { AnswerText, UsedMemories } from "../components/Answer";
import { MemoryDialog, Versions } from "../components/MemoryDialog";
import { DecisionBadge, Pager } from "../components/shared";
import { Button, Empty, ErrorNote, Field, Loading, PageHeader, Panel, TextInput } from "../components/ui";
import { api, errorText, type ChatReply, type Memory } from "../lib/api";
import { endOfDay, onDay, score } from "../lib/format";
import { useDebounced, useLoad } from "../lib/hooks";

const PAGE = 20;

/** The rule of the engine: valid_from <= time < valid_to. Archived memories are never searched. */
const trueAt = (time: string) => (memory: Memory) => {
  const at = Date.parse(time);
  return (
    memory.status !== "archived" &&
    Date.parse(memory.valid_from) <= at &&
    (memory.valid_to === null || at < Date.parse(memory.valid_to))
  );
};

export default function Timeline() {
  const [search, setSearch] = useState("");
  const [changedOnly, setChangedOnly] = useState(false);
  const [offset, setOffset] = useState(0);
  const [open, setOpen] = useState<string | null>(null);
  const [day, setDay] = useState("");
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [reply, setReply] = useState<ChatReply | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const q = useDebounced(search.trim());
  const time = endOfDay(day);
  const list = useLoad(
    (signal) => api.timeline({ q, changed_only: changedOnly, limit: PAGE, offset }, signal),
    JSON.stringify([q, changedOnly, offset]),
  );

  const ask = async (event: FormEvent) => {
    event.preventDefault();
    if (!time || !question.trim()) return;
    setBusy(true);
    setFailure(null);
    setReply(null);
    try {
      setReply(await api.chat(question.trim(), { as_of: time }));
      list.reload(); // the question is a message too, so it may have been stored
    } catch (cause) {
      setFailure(errorText(cause));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PageHeader
        title="Memory Timeline"
        lead="Each fact with its values over time. When a fact changes, the old value is closed with an end date and is not deleted."
      />

      <Panel className="mb-8 p-5">
        <h2 className="text-lg font-semibold tracking-tight">What was true on a day?</h2>
        <p className="mt-1 mb-4 text-sm text-soft">
          Choose a day to mark the values that were true at its end. You can also ask a question about that day.
        </p>
        <form onSubmit={ask} className="grid items-end gap-4 sm:grid-cols-[12rem_minmax(0,1fr)_auto]">
          <Field label="Day">
            <TextInput type="date" value={day} onChange={(event) => setDay(event.target.value)} />
          </Field>
          <Field label="Question (optional)">
            <TextInput maxLength={4000} value={question} onChange={(event) => setQuestion(event.target.value)} />
          </Field>
          <Button type="submit" tone="primary" className="justify-self-start" disabled={!time || !question.trim()} busy={busy}>
            Ask about this day
          </Button>
        </form>
        <div aria-live="polite">
          {failure && (
            <div className="mt-5">
              <ErrorNote title="No answer to this question" message={failure} />
            </div>
          )}
          {reply && (
            <div className="mt-5 grid items-start gap-5 lg:grid-cols-2">
              <div className="space-y-3">
                <p className="text-sm text-soft">Answer for {onDay(reply.as_of)}</p>
                <AnswerText reply={reply} />
                <p className="flex flex-wrap items-center gap-2 text-sm text-soft">
                  Your question was checked like any message:
                  <DecisionBadge decision={reply.ingests[0]!.decision} />
                  keep score {score(reply.ingests[0]!.keep, 3)}, limit {score(reply.ingests[0]!.keep_threshold, 3)}
                </p>
              </div>
              <div className="rounded-lg border border-line">
                <h3 className="border-b border-line px-4 py-3 font-semibold">Memories used</h3>
                <UsedMemories reply={reply} />
              </div>
            </div>
          )}
        </div>
      </Panel>

      <div className="mb-6 flex flex-wrap items-end gap-x-6 gap-y-3">
        <div className="min-w-0 flex-1 basis-64">
          <Field label="Search facts">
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
        <label className="flex min-h-10 cursor-pointer items-center gap-2.5 font-medium">
          <input
            type="checkbox"
            checked={changedOnly}
            onChange={(event) => {
              setChangedOnly(event.target.checked);
              setOffset(0);
            }}
            className="size-4.5 accent-accent"
          />
          Only facts that changed
        </label>
      </div>

      {list.error ? (
        <ErrorNote title="The timeline could not be loaded" message={list.error} onRetry={list.reload} />
      ) : !list.data ? (
        <Loading label="Loading the timeline" />
      ) : list.data.total === 0 ? (
        q || changedOnly ? (
          <Empty icon={SearchX} title={q ? "No fact matches" : "No fact has changed yet"}>
            {q ? "Try other words, or show all facts." : "A changed fact appears here with its old and new value."}
          </Empty>
        ) : (
          <Empty icon={History} title="No facts yet">
            Facts appear here after you tell the assistant something in Chat.
          </Empty>
        )
      ) : (
        <>
          <ul className={"space-y-4 transition-opacity " + (list.loading ? "opacity-60" : "")} aria-busy={list.loading}>
            {list.data.items.map((fact) => (
              <li key={fact.id}>
                <Panel className="p-5">
                  <p className="mb-4 text-sm font-medium text-soft">
                    {fact.versions.length === 1 ? "Not changed" : `${fact.versions.length} versions`}
                    {fact.current_ids.length === 0 && ", no current value"}
                    {fact.current_ids.length > 1 && `, ${fact.current_ids.length} values are current. Check which one is true.`}
                  </p>
                  <div className="pl-2">
                    <Versions versions={fact.versions} onOpen={setOpen} mark={time ? trueAt(time) : undefined} />
                  </div>
                </Panel>
              </li>
            ))}
          </ul>
          <Pager total={list.data.total} offset={offset} size={PAGE} onMove={setOffset} noun={["fact", "facts"]} />
        </>
      )}
      {open && <MemoryDialog id={open} protection={false} onClose={() => setOpen(null)} onChanged={list.reload} />}
    </>
  );
}
