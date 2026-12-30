import { LoaderCircle, MessagesSquare, SendHorizontal } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { DecisionBadge, MessageText, SOURCE_LABEL } from "../components/shared";
import { Button, Empty, ErrorNote, PageHeader, Panel, TextArea } from "../components/ui";
import type { RetrievedMemory, Weights } from "../lib/api";
import { clear, retry, send, useTurns, type Turn } from "../lib/chat";
import { score, when } from "../lib/format";

const MAX = 4000;

const PARTS = [
  { id: "similarity", label: "Similarity" },
  { id: "keep", label: "Keep" },
  { id: "recency", label: "Recency" },
  { id: "trust", label: "Trust" },
] as const;

function UsedMemory({ memory, weights }: { memory: RetrievedMemory; weights: Weights }) {
  return (
    <li className="p-4">
      <MessageText clamp>{memory.text}</MessageText>
      <p className="mt-1 text-sm text-soft">
        {SOURCE_LABEL[memory.source]}, {when(memory.timestamp)}
        {memory.released && ", released from quarantine"}
      </p>
      <table className="mt-3 w-full text-right text-sm tabular-nums">
        <caption className="sr-only">How this memory got its score</caption>
        <thead className="text-soft">
          <tr>
            <th scope="col" className="pb-1 text-left font-medium">
              Part
            </th>
            <th scope="col" className="pb-1 font-medium">
              Value
            </th>
            <th scope="col" className="pb-1 font-medium">
              Weight
            </th>
            <th scope="col" className="pb-1 font-medium">
              Adds
            </th>
          </tr>
        </thead>
        <tbody>
          {PARTS.map(({ id, label }) => (
            <tr key={id}>
              <th scope="row" className="py-0.5 text-left font-normal">
                {label}
              </th>
              <td className="py-0.5">{score(memory[id])}</td>
              <td className="py-0.5">{score(weights[id])}</td>
              <td className="py-0.5">{score(memory[id] * weights[id], 3)}</td>
            </tr>
          ))}
        </tbody>
        <tfoot className="border-t border-line">
          <tr>
            <th scope="row" colSpan={3} className="pt-1.5 text-left font-semibold">
              Total score
            </th>
            <td className="pt-1.5 font-semibold">{score(memory.score, 3)}</td>
          </tr>
        </tfoot>
      </table>
    </li>
  );
}

function TurnView({ turn }: { turn: Turn }) {
  const { reply, error } = turn;
  return (
    <li className="grid scroll-mt-20 items-start gap-6 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
      <div className="min-w-0 space-y-4">
        <div className="ml-auto w-fit max-w-[92%] rounded-2xl rounded-br-sm bg-raised px-4 py-3">
          <span className="sr-only">You said</span>
          <MessageText>{turn.message}</MessageText>
        </div>
        {reply && (
          <div className="flex flex-wrap items-center justify-end gap-x-3 gap-y-1 text-sm text-soft">
            <DecisionBadge decision={reply.ingest.decision} />
            <span className="tabular-nums">
              keep {score(reply.ingest.keep)}, poison {score(reply.ingest.poison)}
            </span>
          </div>
        )}
        {error ? (
          <ErrorNote title="No answer to this message" message={error} onRetry={() => retry(turn)} />
        ) : reply ? (
          <Panel className="w-fit max-w-full rounded-2xl rounded-bl-sm px-4 py-3">
            <span className="sr-only">The assistant answered</span>
            <MessageText>{reply.answer}</MessageText>
            <p className="mt-2 text-sm text-soft">
              {reply.answer_mode === "llm"
                ? "Written by the local language model"
                : "Quoted from memory, because no language model is loaded"}
            </p>
          </Panel>
        ) : (
          <p className="flex items-center gap-2 text-soft">
            <LoaderCircle aria-hidden className="size-4 animate-spin" />
            Searching memory and writing an answer
          </p>
        )}
      </div>
      {reply && (
        <Panel>
          <h2 className="border-b border-line px-4 py-3 text-sm font-semibold">
            {reply.memories.length === 0 ? "No memories used" : `Memories used (${reply.memories.length})`}
          </h2>
          {reply.memories.length === 0 ? (
            <p className="p-4 text-sm text-soft">The memory store was empty when you sent this.</p>
          ) : (
            <ol
              className="divide-y divide-line lg:max-h-[32rem] lg:overflow-y-auto"
              tabIndex={0}
              aria-label="Memories used, best match first"
            >
              {reply.memories.map((memory) => (
                <UsedMemory key={memory.id} memory={memory} weights={reply.weights} />
              ))}
            </ol>
          )}
        </Panel>
      )}
    </li>
  );
}

export default function Chat() {
  const turns = useTurns();
  const [text, setText] = useState("");
  const list = useRef<HTMLOListElement>(null);
  const waiting = turns.some((t) => !t.reply && !t.error);
  const message = text.trim();

  useEffect(() => {
    // Show the newest message at the top, so its answer is visible above the input box.
    list.current?.lastElementChild?.scrollIntoView({ block: "start" });
  }, [turns]);

  const submit = (event?: FormEvent) => {
    event?.preventDefault();
    if (!message || waiting) return;
    send(message);
    setText("");
  };

  return (
    <>
      <PageHeader
        title="Chat"
        lead="Ask a question or tell the assistant something about yourself. Each answer shows which memories were used and how each one scored."
        action={
          turns.length > 0 && (
            <Button onClick={clear} disabled={waiting}>
              Clear this view
            </Button>
          )
        }
      />

      {turns.length === 0 ? (
        <Empty icon={MessagesSquare} title="No messages yet">
          Tell the assistant a fact, such as your favourite food. Then ask about it. Each message is checked before it
          is stored.
        </Empty>
      ) : (
        <ol ref={list} aria-live="polite" className="space-y-10">
          {turns.map((turn) => (
            <TurnView key={turn.id} turn={turn} />
          ))}
        </ol>
      )}

      <form onSubmit={submit} className="sticky bottom-0 mt-8 border-t border-line bg-bg py-4">
        <label htmlFor="message" className="mb-1.5 block text-sm font-medium">
          Your message
        </label>
        <div className="flex items-end gap-3">
          <TextArea
            id="message"
            rows={2}
            maxLength={MAX}
            value={text}
            aria-describedby="message-hint"
            onChange={(event) => setText(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
                event.preventDefault();
                submit();
              }
            }}
          />
          <Button type="submit" tone="primary" icon={SendHorizontal} disabled={!message} busy={waiting}>
            Send
          </Button>
        </div>
        <p id="message-hint" className="mt-1.5 text-sm text-soft">
          Enter sends. Shift and Enter adds a new line.
          {text.length > MAX - 500 && ` ${MAX - text.length} characters left.`}
        </p>
      </form>
    </>
  );
}
