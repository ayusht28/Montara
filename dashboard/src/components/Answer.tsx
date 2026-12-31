import type { ChatReply, RetrievedMemory, Weights } from "../lib/api";
import { score } from "../lib/format";
import { MessageText, period, SOURCE_LABEL } from "./shared";
import { Panel } from "./ui";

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
        {SOURCE_LABEL[memory.source]}. {period(memory)}.
      </p>
      {memory.linked.map((detail) => (
        <div key={detail.id} className="mt-2 border-l-2 border-line pl-3 text-sm">
          <span className="text-soft">Linked detail: </span>
          <MessageText clamp>{detail.text}</MessageText>
        </div>
      ))}
      <details className="mt-2 text-sm">
        <summary className="w-fit rounded font-medium text-accent">Search score {score(memory.score, 3)}</summary>
        <table className="mt-2 w-full text-right tabular-nums">
          <caption className="sr-only">How this memory got its search score</caption>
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
            {PARTS.filter(({ id }) => weights[id] > 0).map(({ id, label }) => (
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
        </table>
      </details>
    </li>
  );
}

export function AnswerText({ reply }: { reply: ChatReply }) {
  return (
    <Panel className="w-fit max-w-full rounded-2xl rounded-bl-sm px-4 py-3">
      <span className="sr-only">The assistant answered</span>
      <MessageText>{reply.answer}</MessageText>
      <p className="mt-2 text-sm text-soft">
        {reply.answer_mode === "llm"
          ? "Written by the local language model"
          : reply.answer_mode === "rule"
            ? "Rule: made from your stored memories, without a language model"
            : "Quoted from memory, without a language model"}
      </p>
    </Panel>
  );
}

export function UsedMemories({ reply }: { reply: ChatReply }) {
  return reply.memories.length === 0 ? (
    <p className="p-4 text-sm text-soft">No stored memory was found for this time.</p>
  ) : (
    <ol
      className="divide-y divide-line lg:max-h-[26rem] lg:overflow-y-auto"
      tabIndex={0}
      aria-label="Memories used, best match first"
    >
      {reply.memories.map((memory) => (
        <UsedMemory key={memory.id} memory={memory} weights={reply.weights} />
      ))}
    </ol>
  );
}
