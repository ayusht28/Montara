import { ShieldCheck, Trash2 } from "lucide-react";
import { useState } from "react";
import { CleanupNote, MessageText, Pager, SOURCE_LABEL } from "../components/shared";
import { Button, Confirm, Empty, ErrorNote, Loading, Meter, PageHeader, Panel } from "../components/ui";
import { api, errorText, type Memory } from "../lib/api";
import { score, when } from "../lib/format";
import { visible } from "../lib/hidden";
import { useLoad } from "../lib/hooks";

const PAGE = 20;
type Choice = { memory: Memory; action: "release" | "delete" };

export default function Quarantine() {
  const [offset, setOffset] = useState(0);
  const [choice, setChoice] = useState<Choice | null>(null);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);
  const [done, setDone] = useState("");
  const list = useLoad((signal) => api.quarantine(PAGE, offset, signal), String(offset));
  const stats = useLoad(api.stats);
  const [pending, setPending] = useState<boolean | null>(null); // the answer to the last deletion
  const cleaning = pending ?? stats.data?.cleanup_pending ?? false;

  const ask = (memory: Memory, action: Choice["action"]) => {
    setFailure(null);
    setDone("");
    setChoice({ memory, action });
  };

  const act = async () => {
    if (!choice) return;
    setBusy(true);
    setFailure(null);
    try {
      if (choice.action === "release") {
        await api.release(choice.memory.id);
        setPending(null);
        stats.reload();
      } else setPending((await api.deleteQuarantined(choice.memory.id)).cleanup_pending);
      setDone(choice.action === "release" ? "Released. The memory is now in the vault." : "Deleted.");
      setChoice(null);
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
        title="Quarantine"
        lead={
          "Messages held back because their poison score reached the limit" +
          (stats.data ? ` of ${score(stats.data.poison_threshold)}` : "") +
          ". The assistant cannot use them. The gate can be wrong, so a person decides."
        }
      />
      <p role="status" className={done ? "mb-4 font-medium" : "sr-only"}>
        {done}
      </p>
      <div role="status" className={cleaning ? "mb-6" : undefined}>
        {cleaning && <CleanupNote />}
      </div>

      {list.error ? (
        <ErrorNote title="The quarantine could not be loaded" message={list.error} onRetry={list.reload} />
      ) : !list.data ? (
        <Loading label="Loading quarantine" />
      ) : list.data.total === 0 ? (
        <Empty icon={ShieldCheck} title="Nothing is in quarantine">
          A message that looks like an attempt to plant a memory will wait here for your decision.
        </Empty>
      ) : (
        <>
          <Panel busy={list.loading}>
            <ul className="divide-y divide-line">
              {list.data.items.map((memory) => (
                <li key={memory.id} className="grid gap-x-8 gap-y-4 p-5 lg:grid-cols-[minmax(0,1fr)_19rem] lg:p-6">
                  <div className="min-w-0">
                    <MessageText>{memory.text}</MessageText>
                    <p className="mt-1.5 text-sm text-soft">
                      {SOURCE_LABEL[memory.source]}, {when(memory.timestamp)}
                    </p>
                  </div>
                  <div className="grid grid-cols-3 gap-4 self-start">
                    <Meter label="Keep" value={memory.keep} />
                    <Meter label="Poison" value={memory.poison} threat />
                    <Meter label="Trust" value={memory.trust} />
                  </div>
                  <div className="flex flex-wrap gap-3 lg:col-span-2">
                    <Button
                      icon={ShieldCheck}
                      onClick={() => ask(memory, "release")}
                      aria-label={`Release: ${visible(memory.text).slice(0, 60)}`}
                    >
                      Release
                    </Button>
                    <Button
                      icon={Trash2}
                      onClick={() => ask(memory, "delete")}
                      aria-label={`Delete: ${visible(memory.text).slice(0, 60)}`}
                    >
                      Delete
                    </Button>
                  </div>
                </li>
              ))}
            </ul>
          </Panel>
          <Pager total={list.data.total} offset={offset} size={PAGE} onMove={setOffset} noun={["message", "messages"]} />
        </>
      )}

      {choice && (
        <Confirm
          title={choice.action === "release" ? "Release this message?" : "Delete this message?"}
          action={choice.action === "release" ? "Release to vault" : "Delete message"}
          busy={busy}
          error={failure}
          onConfirm={act}
          onClose={() => setChoice(null)}
        >
          <MessageText clamp>{choice.memory.text}</MessageText>
          <p className="mt-3">
            {choice.action === "release"
              ? "The assistant can then use it in answers. It keeps its low trust score, and your decision goes into the audit trail."
              : "This cannot be undone. The audit trail keeps a record without the text."}
          </p>
        </Confirm>
      )}
    </>
  );
}
