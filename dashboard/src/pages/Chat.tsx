import { LoaderCircle, MessagesSquare, SendHorizontal } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { AnswerText, UsedMemories } from "../components/Answer";
import { MemoryDialog } from "../components/MemoryDialog";
import { DecisionDetails, MessageText } from "../components/shared";
import { Button, Empty, ErrorNote, Field, PageHeader, Panel, Select, TextArea, TextInput } from "../components/ui";
import type { Moment } from "../lib/api";
import { clear, retry, send, useTurns, type Turn } from "../lib/chat";
import { endOfDay, onDay } from "../lib/format";

const MAX = 4000;
const EXAMPLES = ["I live in Surat", "I moved to Pune", "I would like to move to Washington DC", "Where do I live now?"];
type Time = "now" | "day" | "all";

const momentText = ({ as_of, include_past }: Moment) =>
  as_of ? `Asked about ${onDay(as_of)}` : include_past ? "Asked about all times" : null;

function TurnView({ turn, onOpen }: { turn: Turn; onOpen: (id: string) => void }) {
  const { reply, error } = turn;
  const time = momentText(turn.moment);
  return (
    <li className="grid scroll-mt-36 items-start gap-6 lg:scroll-mt-20 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
      <div className="min-w-0 space-y-4">
        <div className="ml-auto w-fit max-w-[92%] rounded-2xl rounded-br-sm bg-raised px-4 py-3">
          <span className="sr-only">You said</span>
          <MessageText>{turn.message}</MessageText>
          {time && <p className="mt-1 text-sm text-soft">{time}</p>}
        </div>
        {error ? (
          <ErrorNote title="No answer to this message" message={error} onRetry={() => retry(turn)} />
        ) : reply ? (
          <AnswerText reply={reply} />
        ) : (
          <p className="flex items-center gap-2 text-soft">
            <LoaderCircle aria-hidden className="size-4 animate-spin" />
            Searching memory and writing an answer
          </p>
        )}
      </div>
      {reply && (
        <Panel>
          <section aria-label="Decision on this message" className="p-4">
            <h2 className="mb-3 font-semibold">Is your message worth remembering?</h2>
            <div className="space-y-5">
              {reply.ingests.map((result, index) => (
                <div key={index}>
                  {reply.ingests.length > 1 && <MessageText clamp>{result.text}</MessageText>}
                  <DecisionDetails result={result} onOpen={onOpen} />
                </div>
              ))}
            </div>
          </section>
          <h2 className="border-y border-line px-4 py-3 font-semibold">Memories used for the answer ({reply.memories.length})</h2>
          <UsedMemories reply={reply} />
        </Panel>
      )}
    </li>
  );
}

export default function Chat() {
  const turns = useTurns();
  const [text, setText] = useState("");
  const [time, setTime] = useState<Time>("now");
  const [day, setDay] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const list = useRef<HTMLOListElement>(null);
  const box = useRef<HTMLFormElement>(null);
  const waiting = turns.some((t) => !t.reply && !t.error);
  const message = text.trim();
  const asOf = time === "day" ? endOfDay(day) : null;
  const ready = message !== "" && (time !== "day" || asOf !== null);

  useEffect(() => {
    // Show the newest message at the top, so its answer is visible above the input box.
    list.current?.lastElementChild?.scrollIntoView({ block: "start" });
  }, [turns]);

  const submit = (event?: FormEvent) => {
    event?.preventDefault();
    if (!ready || waiting) return;
    send(message, asOf ? { as_of: asOf } : time === "all" ? { include_past: true } : {});
    setText("");
  };

  return (
    <>
      <PageHeader
        title="Chat"
        lead="Tell the assistant something, or ask about it. For every message you see the keep score, the limit and what was done with it."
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
          <p>Try these in order. A click puts the text into the box below.</p>
          <div className="mt-4 flex flex-wrap gap-2">
            {EXAMPLES.map((example) => (
              <Button
                key={example}
                onClick={() => {
                  setText(example);
                  box.current?.querySelector("textarea")?.focus();
                }}
              >
                {example}
              </Button>
            ))}
          </div>
        </Empty>
      ) : (
        <ol ref={list} aria-live="polite" className="space-y-10">
          {turns.map((turn) => (
            <TurnView key={turn.id} turn={turn} onOpen={setOpen} />
          ))}
        </ol>
      )}

      <form ref={box} onSubmit={submit} className="sticky bottom-0 mt-8 border-t border-line bg-bg py-4">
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
          <Button type="submit" tone="primary" icon={SendHorizontal} disabled={!ready} busy={waiting}>
            Send
          </Button>
        </div>
        <div className="mt-3 flex flex-wrap items-end gap-3">
          <div className="w-44">
            <Field label="Search memories">
              <Select value={time} onChange={(event) => setTime(event.target.value as Time)}>
                <option value="now">True now</option>
                <option value="day">True on a day</option>
                <option value="all">Now and in the past</option>
              </Select>
            </Field>
          </div>
          {time === "day" && (
            <div className="w-44">
              <Field label="Day">
                <TextInput type="date" required value={day} onChange={(event) => setDay(event.target.value)} />
              </Field>
            </div>
          )}
          <p id="message-hint" className="hidden pb-2 text-sm text-soft sm:block">
            Enter sends. Shift and Enter adds a new line.
            {text.length > MAX - 500 && ` ${MAX - text.length} characters left.`}
          </p>
        </div>
      </form>
      {open && <MemoryDialog id={open} protection={false} onClose={() => setOpen(null)} />}
    </>
  );
}
