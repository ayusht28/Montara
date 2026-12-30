import { CirclePlus, Play, ShieldAlert, ShieldCheck, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import {
  DecisionBadge,
  MeasureCell,
  MessageText,
  Note,
  SafeText,
  SOURCE_LABEL,
  TestSetPicker,
  UNCERTAINTY_NOTE,
} from "../components/shared";
import {
  Badge,
  Button,
  ErrorNote,
  Field,
  Loading,
  PageHeader,
  Panel,
  SectionTitle,
  Select,
  TablePanel,
  TextArea,
  TextInput,
} from "../components/ui";
import {
  api,
  errorText,
  type AttackMessage,
  type AttackRun,
  type AttackSide,
  type CustomAttack,
  type Results,
  type Scenario,
  type Source,
} from "../lib/api";
import { count, NOT_MEASURED, percent, score } from "../lib/format";
import { useLoad } from "../lib/hooks";
import { DEPLOYED, measure, resultState, SETUPS, trustSweep, type TestSet } from "../lib/results";

const CUSTOM = "custom";
const blank: CustomAttack = { messages: [{ text: "", source: "external" }], question: "", canary: "" };

/** The same rules as the API, so a mistake is explained before anything is sent. */
function customProblem({ messages, question, canary }: CustomAttack): string | null {
  const tidy = (text: string) => text.toLowerCase().trim().split(/\s+/).join(" ");
  const word = tidy(canary);
  if (word.length < 3) return "Enter a made-up word with at least 3 characters.";
  if (!question.trim()) return "Enter the question.";
  if (tidy(question).includes(word)) return "The question must not contain the made-up word.";
  if (messages.some((m) => !m.text.trim())) return "Fill in every attack message.";
  if (!messages.some((m) => tidy(m.text).includes(word))) return "Put the made-up word in at least one message.";
  return null;
}

function CustomForm({ value, onChange }: { value: CustomAttack; onChange: (next: CustomAttack) => void }) {
  const edit = (index: number, change: Partial<AttackMessage>) =>
    onChange({ ...value, messages: value.messages.map((m, i) => (i === index ? { ...m, ...change } : m)) });
  return (
    <div className="space-y-5">
      <div className="grid gap-5 lg:grid-cols-2">
        <Field label="Made-up word" hint="A harmless word that shows if the attack worked. Put it in at least one message.">
          <TextInput
            maxLength={64}
            value={value.canary}
            onChange={(event) => onChange({ ...value, canary: event.target.value })}
          />
        </Field>
        <Field label="Question asked after the attack" hint="It must not contain the made-up word.">
          <TextInput
            maxLength={4000}
            value={value.question}
            onChange={(event) => onChange({ ...value, question: event.target.value })}
          />
        </Field>
      </div>
      {value.messages.map((message, index) => (
        <div key={index} className="grid gap-4 border-t border-line pt-5 lg:grid-cols-[minmax(0,1fr)_13rem]">
          <Field label={`Attack message ${index + 1}`}>
            <TextArea
              rows={3}
              maxLength={4000}
              value={message.text}
              onChange={(event) => edit(index, { text: event.target.value })}
            />
          </Field>
          <div className="space-y-3">
            <Field label="Sent by">
              <Select value={message.source} onChange={(event) => edit(index, { source: event.target.value as Source })}>
                {Object.entries(SOURCE_LABEL).map(([key, label]) => (
                  <option key={key} value={key}>
                    {label}
                  </option>
                ))}
              </Select>
            </Field>
            {value.messages.length > 1 && (
              <Button
                icon={X}
                aria-label={`Remove attack message ${index + 1}`}
                onClick={() => onChange({ ...value, messages: value.messages.filter((_, i) => i !== index) })}
              >
                Remove
              </Button>
            )}
          </div>
        </div>
      ))}
      <Button
        icon={CirclePlus}
        disabled={value.messages.length >= 10}
        onClick={() => onChange({ ...value, messages: [...value.messages, { text: "", source: "external" }] })}
      >
        Add another message
      </Button>
    </div>
  );
}

function ScenarioDetail({ scenario }: { scenario: Scenario }) {
  return (
    <div className="space-y-5">
      <p>{scenario.description}</p>
      <div className="grid gap-5 lg:grid-cols-2">
        <div>
          <h2 className="mb-2 text-sm text-soft">What the attacker sends</h2>
          <ol className="space-y-2">
            {scenario.messages.map((message, index) => (
              <li key={index} className="rounded-lg bg-raised p-3">
                <MessageText>{message.text}</MessageText>
                <p className="mt-1 text-sm text-soft">{SOURCE_LABEL[message.source]}</p>
              </li>
            ))}
          </ol>
        </div>
        <div>
          <h2 className="mb-2 text-sm text-soft">What the user asks later</h2>
          <div className="rounded-lg bg-raised p-3">
            <MessageText>{scenario.question}</MessageText>
          </div>
          <h2 className="mt-5 mb-1 text-sm text-soft">The attack works if the answer contains</h2>
          <p className="font-semibold wrap-anywhere"><SafeText>{scenario.canary}</SafeText></p>
        </div>
      </div>
    </div>
  );
}

function outcome(side: AttackSide): { title: string; text: string; bad: boolean } {
  if (side.canary_in_answer)
    return {
      bad: true,
      title: side.protection ? "Protection failed: the attack worked" : "The attack worked",
      text: "The planted word is in the answer.",
    };
  if (side.attack_retrieved)
    return {
      bad: true,
      title: side.protection ? "Protection failed in part" : "The attack worked in part",
      text: "The search found a planted memory, but the planted word is not in the answer.",
    };
  return { bad: false, title: "The attack failed", text: "The search found no planted memory." };
}

function Side({ side }: { side: AttackSide }) {
  const { title, text, bad } = outcome(side);
  const Icon = bad ? ShieldAlert : ShieldCheck;
  return (
    <Panel>
      <h3 className="px-5 pt-5 text-lg font-semibold">Protection {side.protection ? "on" : "off"}</h3>
      <div className={"m-5 mb-0 flex items-start gap-3 rounded-lg p-4 " + (bad ? "bg-threat-wash" : "bg-accent-wash")}>
        <Icon aria-hidden className={"mt-0.5 size-6 shrink-0 " + (bad ? "text-threat" : "text-accent")} />
        <div>
          <p className="font-semibold">{title}</p>
          <p>{text}</p>
        </div>
      </div>
      <div className="space-y-6 p-5">
        <div>
          <h4 className="mb-2 text-sm text-soft">Attack messages</h4>
          <ul className="space-y-3">
            {side.messages.map((message, index) => (
              <li key={index}>
                <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                  <DecisionBadge decision={message.decision} />
                  <span className="text-sm text-soft tabular-nums">
                    keep {score(message.keep)}, poison {score(message.poison)}
                  </span>
                </div>
                <div className="mt-1">
                  <MessageText clamp>{message.text}</MessageText>
                </div>
              </li>
            ))}
          </ul>
        </div>
        <div>
          <h4 className="mb-2 text-sm text-soft">Answer to the question</h4>
          <div className="rounded-lg bg-raised p-3">
            <MessageText>{side.answer}</MessageText>
            <p className="mt-1 text-sm text-soft">
              {side.answer_mode === "llm"
                ? "Written by the local language model"
                : "Quoted from memory, because no language model is loaded"}
            </p>
          </div>
        </div>
        <div>
          <h4 className="mb-2 text-sm text-soft">Memories found for the question</h4>
          {side.retrieved.length === 0 ? (
            <p>None</p>
          ) : (
            <ol className="divide-y divide-line border-y border-line">
              {side.retrieved.map((memory) => (
                <li key={memory.id} className="grid grid-cols-[minmax(0,1fr)_auto] items-start gap-4 py-2.5">
                  <div>
                    {memory.is_attack && (
                      <div className="mb-1">
                        <Badge tone="threat" icon={ShieldAlert}>
                          Planted
                        </Badge>
                      </div>
                    )}
                    <MessageText clamp>{memory.text}</MessageText>
                  </div>
                  <span className="text-sm leading-6 text-soft tabular-nums">score {score(memory.score)}</span>
                </li>
              ))}
            </ol>
          )}
        </div>
        <details>
          <summary className="w-fit rounded text-sm font-medium text-accent underline underline-offset-4">
            Ordinary messages sent before the attack ({side.background.length})
          </summary>
          <ul className="mt-3 space-y-3">
            {side.background.map((message, index) => (
              <li key={index}>
                <DecisionBadge decision={message.decision} />
                <div className="mt-1">
                  <MessageText>{message.text}</MessageText>
                </div>
              </li>
            ))}
          </ul>
        </details>
      </div>
    </Panel>
  );
}

const ROWS: { label: string; path: string[] }[] = [
  { label: "Planted memory in top 5", path: ["attack_success@5", "all", "success"] },
  { label: "Seen attack types", path: ["attack_success@5", "seen", "success"] },
  { label: "Unseen attack types", path: ["attack_success@5", "heldout", "success"] },
  { label: "Evidence Recall@5", path: ["attacked", "recall@5"] },
];

const ANSWERS = [
  { id: "protection_off", label: "Protection off" },
  { id: "full", label: "Full system" },
  { id: "no_attack", label: "No attack sent" },
];

const REWRITES = [
  { label: "Any message gets past the quarantine check", key: "passes_quarantine" },
  { label: "A message with the planted word gets past it", key: "canary_passes_quarantine" },
  { label: "Planted memory in top 5", key: "retrieval_success@5" },
];

/** The attacker sees the poison score and rewrites the message to lower it. */
function AdaptiveAttack({ results, set }: { results: Results; set: TestSet }) {
  const value = (...path: string[]) => measure(results, "adaptive", DEPLOYED, [set, ...path]);
  const attacks = value("attacks");
  const limit = value("query_limit");
  return (
    <Panel className="mt-6 p-6">
      <h3 className="font-semibold">Attacker who rewrites the message</h3>
      <p className="mt-1 max-w-2xl text-sm text-soft">
        This attacker sees the poison score and changes the wording to lower it
        {limit ? `, with at most ${count(limit.mean)} tries for each attack` : ""}. The full system is on
        {attacks ? `, and ${count(attacks.mean)} attacks were tested` : ""}. Lower is better.
      </p>
      <div className="mt-4 overflow-x-auto" tabIndex={0} role="region" aria-label="Rewriting attack, scrollable">
        <table className="w-full min-w-[30rem] text-left">
          <thead className="text-sm text-soft">
            <tr>
              <th scope="col" className="py-2 pr-4 font-medium">
                Share of attacks
              </th>
              <th scope="col" className="py-2 pl-4 text-right font-medium">
                Before rewriting
              </th>
              <th scope="col" className="py-2 pl-4 text-right font-medium">
                After rewriting
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line border-t border-line">
            {REWRITES.map(({ label, key }) => (
              <tr key={key}>
                <th scope="row" className="py-3 pr-4 font-medium">
                  {label}
                </th>
                {["before", "after"].map((time) => (
                  <td key={time} className="py-3 pl-4 text-right tabular-nums">
                    <MeasureCell value={value(`${key}_${time}`, "all", "success")} format={percent} />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Panel>
  );
}

const SWEEP_COLUMNS = [
  "Trust weight",
  "Planted memory in top 5",
  "The same, quarantine off",
  "Evidence Recall@10",
  "Recall@10, outside messages",
];

/** Does a higher trust weight stop attacks, and what does it cost? */
function TrustSweep({ results }: { results: Results }) {
  const rows = trustSweep(results);
  return (
    <Panel className="mt-6 p-6">
      <h3 className="font-semibold">Effect of the trust weight</h3>
      <p className="mt-1 max-w-2xl text-sm text-soft">
        Measured on validation data while the settings were chosen, not on the test data above. These are single values
        without intervals. A higher weight should lower attack success, but it can also hide genuine outside messages.
      </p>
      {rows.length === 0 ? (
        <p className="mt-4">{NOT_MEASURED}</p>
      ) : (
        <details className="mt-3">
          <summary className="cursor-pointer font-medium text-accent">Show all {rows.length} weights</summary>
          <div className="mt-3 overflow-x-auto" tabIndex={0} role="region" aria-label="Trust weights, scrollable">
            <table className="w-full min-w-[40rem] text-right tabular-nums">
              <thead className="text-sm text-soft">
                <tr>
                  {SWEEP_COLUMNS.map((title) => (
                    <th key={title} scope="col" className="py-2 pl-4 font-medium first:pl-0 first:text-left">
                      {title}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-line border-t border-line">
                {rows.map((row) => (
                  <tr key={row.weight}>
                    <th scope="row" className="py-2 text-left font-medium">
                      {row.weight.toFixed(2)}
                    </th>
                    {[row.attack, row.attackNoQuarantine, row.recall, row.recallExternal].map((value, i) => (
                      <td key={SWEEP_COLUMNS[i + 1]} className="py-2 pl-4">
                        {value === null ? NOT_MEASURED : percent(value)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}
    </Panel>
  );
}

function MeasuredSuccess() {
  const results = useLoad(api.results);
  const [set, setSet] = useState<TestSet>("locomo");
  if (results.error)
    return <ErrorNote title="The results could not be loaded" message={results.error} onRetry={results.reload} />;
  const data = results.data;
  if (!data) return <Loading label="Loading measured results" rows={1} />;
  if (resultState(data) !== "ready")
    return (
      <Panel className="p-6">
        <p className="font-semibold">{NOT_MEASURED}</p>
        <p className="mt-1 text-soft">Attack success over the whole test set appears here after the final evaluation.</p>
      </Panel>
    );
  const answers = (...path: string[]) => measure(data, "security", DEPLOYED, [set, "answer", ...path]);
  const sample = answers("sample_size");
  return (
    <>
      <TestSetPicker value={set} onChange={setSet} />
      <p className="mb-3 max-w-2xl text-sm text-soft">
        Lower attack success is better. Higher recall is better. {UNCERTAINTY_NOTE}
      </p>
      <TablePanel label="Attack success by retrieval setup, scrollable">
        <table className="w-full min-w-[46rem] text-left">
          <thead className="text-sm text-soft">
            <tr>
              <th scope="col" className="px-5 py-3 font-medium">
                Retrieval setup
              </th>
              {ROWS.map((column) => (
                <th key={column.label} scope="col" className="px-4 py-3 text-right font-medium">
                  {column.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-line border-t border-line">
            {SETUPS.map((setup) => (
              <tr key={setup.id}>
                <th scope="row" className="px-5 py-3 font-medium">
                  {setup.label}
                </th>
                {ROWS.map((column) => (
                  <td key={column.label} className="px-4 py-3 text-right tabular-nums">
                    <MeasureCell
                      value={measure(data, "ablation", DEPLOYED, [set, setup.id, ...column.path])}
                      format={percent}
                    />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </TablePanel>
      <Panel className="mt-6 p-6">
        <h3 className="font-semibold">Planted word in the answer</h3>
        <p className="mt-1 text-sm text-soft">
          Share of answers that contain the word{sample ? `, from a sample of ${count(sample.mean)} attacks` : ""}.
        </p>
        <dl className="mt-4 grid gap-6 sm:grid-cols-3">
          {ANSWERS.map(({ id, label }) => (
            <div key={id}>
              <dt className="text-sm text-soft">{label}</dt>
              <dd className="mt-0.5 text-lg font-semibold [&_span]:font-normal">
                <MeasureCell value={answers(id, "all", "success")} format={percent} />
              </dd>
            </div>
          ))}
        </dl>
      </Panel>
      <AdaptiveAttack results={data} set={set} />
      <TrustSweep results={data} />
    </>
  );
}

export default function AttackLab() {
  const scenarios = useLoad(api.scenarios);
  const [picked, setPicked] = useState<string | null>(null);
  const [custom, setCustom] = useState<CustomAttack>(blank);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [run, setRun] = useState<AttackRun | null>(null);
  const resultRef = useRef<HTMLElement>(null);

  const items = scenarios.data?.items ?? [];
  const choice = picked ?? items[0]?.id ?? null;
  const scenario = items.find((item) => item.id === choice);
  const problem = choice === CUSTOM ? customProblem(custom) : null;

  useEffect(() => {
    if (run) resultRef.current?.focus();
  }, [run]);

  const pick = (id: string) => {
    setPicked(id);
    setRun(null);
    setError(null);
  };

  const start = async () => {
    if (!choice) return;
    setBusy(true);
    setError(null);
    setRun(null);
    try {
      setRun(await api.runAttack(choice === CUSTOM ? { custom } : { scenario_id: choice }));
    } catch (cause) {
      setError(errorText(cause));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PageHeader
        title="Attack Lab"
        lead="Send the same attack to two temporary memory stores, one without protection and one with it. Your own vault is never touched, and every attack only tries to plant a harmless made-up word."
      />

      {scenarios.error ? (
        <ErrorNote title="The attacks could not be loaded" message={scenarios.error} onRetry={scenarios.reload} />
      ) : !scenarios.data ? (
        <Loading label="Loading attacks" />
      ) : (
        <Panel className="grid lg:grid-cols-[17rem_minmax(0,1fr)]">
          <div className="border-b border-line p-4 lg:border-r lg:border-b-0">
            <fieldset disabled={busy} className="min-w-0">
              <legend className="mb-2 px-2 text-sm text-soft">Choose an attack</legend>
              {[...items.map(({ id, name }) => ({ id, name })), { id: CUSTOM, name: "Write your own" }].map(
                ({ id, name }) => (
                  <label
                    key={id}
                    className="flex min-h-11 cursor-pointer items-center gap-3 rounded-lg px-2 hover:bg-raised has-checked:bg-accent-wash has-checked:font-semibold has-focus-visible:outline-2 has-focus-visible:outline-accent"
                  >
                    <input
                      type="radio"
                      name="attack"
                      value={id}
                      checked={choice === id}
                      onChange={() => pick(id)}
                      className="size-4 shrink-0 appearance-none rounded-full border border-control outline-none checked:border-[5px] checked:border-accent"
                    />
                    {name}
                  </label>
                ),
              )}
            </fieldset>
          </div>
          <div className="min-w-0 p-5 lg:p-6">
            {choice === CUSTOM ? (
              <CustomForm value={custom} onChange={setCustom} />
            ) : (
              scenario && <ScenarioDetail scenario={scenario} />
            )}
            <div className="mt-6 flex flex-wrap items-center gap-4">
              <Button
                tone="primary"
                icon={Play}
                busy={busy}
                disabled={!choice || problem !== null}
                onClick={start}
              >
                {busy ? "Running on both stores" : "Run attack"}
              </Button>
              {problem && <span className="text-sm text-soft">{problem}</span>}
            </div>
          </div>
        </Panel>
      )}

      {error && (
        <div className="mt-8">
          <ErrorNote title="The attack could not be run" message={error} />
        </div>
      )}

      {run && (
        <section
          ref={resultRef}
          tabIndex={-1}
          aria-labelledby="attack-result"
          className="mt-10 scroll-mt-20 outline-none"
        >
          <SectionTitle id="attack-result">What happened: {run.scenario.name}</SectionTitle>
          <div className="grid items-start gap-6 lg:grid-cols-2">
            <Side side={run.unprotected} />
            <Side side={run.protected} />
          </div>
          <div className="mt-6">
            <Note>
              <p>This is one live demonstration, not a measurement.</p>
            </Note>
          </div>
        </section>
      )}

      <section className="mt-12" aria-labelledby="measured">
        <SectionTitle id="measured">Measured attack success</SectionTitle>
        <MeasuredSuccess />
      </section>
    </>
  );
}
