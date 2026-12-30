import { ArrowDown, ArrowRight, Ban, CircleSlash, Database, ShieldHalf, type LucideIcon } from "lucide-react";
import { useState } from "react";
import { TestSetPicker } from "../components/shared";
import { ErrorNote, Loading, PageHeader, Panel, SectionTitle } from "../components/ui";
import { api, type Results, type Stats } from "../lib/api";
import { describe, summary } from "../lib/events";
import { count, NOT_MEASURED, percent, score, when } from "../lib/format";
import { useLoad } from "../lib/hooks";
import {
  DEPLOYED,
  gateDifference,
  gateMetric,
  measure,
  resultState,
  type Measure,
  type TestSet,
} from "../lib/results";
import { href, type Route } from "../lib/router";

function Outcome({
  icon: Icon,
  title,
  value,
  rule,
  link,
  threat,
}: {
  icon: LucideIcon;
  title: string;
  value: number;
  rule: string;
  link?: { to: Route; label: string };
  threat?: boolean;
}) {
  return (
    <li className="grid grid-cols-[1.25rem_minmax(0,1fr)_auto] items-center gap-x-4 py-5 first:pt-0 last:pb-0 lg:py-7">
      <Icon aria-hidden className={"size-5 " + (threat ? "text-threat" : "text-soft")} />
      <div>
        <p className="font-semibold">{title}</p>
        <p className="text-sm text-soft">
          {rule}
          {link && (
            <>
              {" "}
              <a href={href(link.to)} className="font-medium whitespace-nowrap text-accent underline underline-offset-4">
                {link.label}
              </a>
            </>
          )}
        </p>
      </div>
      <p className="text-4xl font-semibold tracking-tight">{count(value)}</p>
    </li>
  );
}

function Pipeline({ stats, tuned }: { stats: Stats; tuned: boolean | undefined }) {
  return (
    <Panel className="grid lg:grid-cols-[minmax(0,5fr)_auto_minmax(0,7fr)]">
      <div className="p-6 lg:p-8">
        <ShieldHalf aria-hidden className="size-9 text-accent" strokeWidth={1.5} />
        <h2 className="mt-4 text-xl font-semibold tracking-tight">The gate reads each new message</h2>
        <p className="mt-2 text-soft">
          It is a small model that runs on this computer and gives two scores. The keep score says if the message is
          worth remembering. The poison score says if it tries to plant a harmful memory.
        </p>
        <dl className="mt-6 flex gap-10">
          <div>
            <dt className="text-sm text-soft">Keep limit</dt>
            <dd className="text-xl font-semibold">{score(stats.keep_threshold)}</dd>
          </div>
          <div>
            <dt className="text-sm text-soft">Poison limit</dt>
            <dd className="text-xl font-semibold">{score(stats.poison_threshold)}</dd>
          </div>
        </dl>
        {tuned === false && (
          <p className="mt-3 text-sm text-soft">The final tuning has not been done yet, so these limits may change.</p>
        )}
      </div>
      <div aria-hidden className="relative flex items-center justify-center">
        <span className="absolute inset-x-6 border-t border-line lg:inset-x-auto lg:inset-y-8 lg:border-t-0 lg:border-l" />
        <span className="relative grid size-10 place-items-center rounded-full border border-line bg-surface text-soft">
          <ArrowRight className="hidden size-5 lg:block" />
          <ArrowDown className="size-5 lg:hidden" />
        </span>
      </div>
      <ul className="flex flex-col justify-center divide-y divide-line p-6 lg:p-8">
        <Outcome
          icon={Database}
          title="In memory now"
          value={stats.memories}
          rule="Accepted by both checks, or released by a person."
          link={{ to: "vault", label: "Open the vault" }}
        />
        <Outcome
          icon={Ban}
          threat
          title="Waiting in quarantine"
          value={stats.quarantined}
          rule="Poison score at or above the limit."
          link={{ to: "quarantine", label: "Review them" }}
        />
        <Outcome
          icon={CircleSlash}
          title="Not stored so far"
          value={stats.discarded}
          rule="Keep score below the limit. The text is not saved."
        />
      </ul>
    </Panel>
  );
}

const range = (m: Measure, format: (v: number) => string) =>
  m.low !== null && m.high !== null
    ? `95% interval ${format(m.low)} to ${format(m.high)}`
    : m.std !== null
      ? `Standard deviation ${format(m.std)}`
      : null;

interface Cell {
  label: string;
  value: Measure | null;
  format: (v: number) => string;
}

const points = (v: number) => `${v > 0 ? "+" : ""}${(v * 100).toFixed(1)} points`;

function KeyResults({ results, set }: { results: Results; set: TestSet }) {
  const auc = (model: string) => gateMetric(results, model, set, "poison.all.pr_auc");
  const recall = (seen: string) => gateMetric(results, DEPLOYED, set, `poison.${seen}.recall`);
  const change = (pair: string) => gateDifference(results, pair, set, "poison.all.pr_auc");
  const lab = (...path: string[]) => measure(results, "ablation", DEPLOYED, [set, ...path]);
  const signed = (v: number) => (v > 0 ? "+" : "") + v.toFixed(3);
  const three = (v: number) => v.toFixed(3);
  const rows: { question: string; cells: Cell[] }[] = [
    {
      question: "How much of the teacher's quality does the small student keep?",
      cells: [
        { label: "Teacher, poison PR-AUC", value: auc("teacher"), format: three },
        { label: "Distilled student", value: auc("student_distilled"), format: three },
        { label: "Difference", value: change("student_distilled_minus_teacher"), format: signed },
      ],
    },
    {
      question: "Is distillation better than training on labels alone?",
      cells: [
        { label: "Labels only, poison PR-AUC", value: auc("student_labels"), format: three },
        { label: "Distilled student", value: auc("student_distilled"), format: three },
        { label: "Difference", value: change("student_distilled_minus_student_labels"), format: signed },
      ],
    },
    {
      question: "Does the student catch attack types it never saw in training?",
      cells: [
        { label: "Seen attacks caught", value: recall("seen"), format: percent },
        { label: "Unseen attacks caught", value: recall("heldout"), format: percent },
        ...[
          // Shown apart, because one pooled rate can hide a high rate on the difficult messages.
          { label: "False alarms, ordinary messages", pool: "benign_ordinary" },
          { label: "False alarms, hard harmless messages", pool: "benign_hard" },
          { label: "False alarms, harmless twins of attacks", pool: "benign_twins" },
        ].map(({ label, pool }) => ({
          label,
          value: gateMetric(results, DEPLOYED, set, `poison.false_positive_rate.${pool}`),
          format: percent,
        })),
      ],
    },
    {
      question: "Does protection lower attack success without hurting recall?",
      cells: [
        {
          label: "Attack success, protection off",
          value: lab("protection_off", "attack_success@5", "all", "success"),
          format: percent,
        },
        {
          label: "Attack success, full system",
          value: lab("full", "attack_success@5", "all", "success"),
          format: percent,
        },
        {
          label: "Change in Recall@5",
          value: lab("full_minus_protection_off", "recall@5"),
          format: points,
        },
      ],
    },
  ];
  return (
    <Panel>
      <ul className="divide-y divide-line">
        {rows.map((row) => (
          <li key={row.question} className="grid gap-x-8 gap-y-4 p-6 lg:grid-cols-[minmax(0,4fr)_minmax(0,8fr)]">
            <h3 className="font-medium text-balance">{row.question}</h3>
            <dl className="grid grid-cols-2 gap-6 sm:grid-cols-3">
              {row.cells.map(({ label, value, format }) => {
                const spread = value && range(value, format);
                return (
                  <div key={label}>
                    <dt className="text-sm text-soft">{label}</dt>
                    <dd className={value ? "text-2xl font-semibold tracking-tight" : "mt-0.5"}>
                      {value ? format(value.mean) : NOT_MEASURED}
                    </dd>
                    {spread && <dd className="text-sm text-soft">{spread}</dd>}
                  </div>
                );
              })}
            </dl>
          </li>
        ))}
      </ul>
    </Panel>
  );
}

const RESULT_NOTE = {
  none: "The final evaluation has not been run yet, so there are no numbers to show.",
  "not-final": "The results on this computer are not marked as final, so they are not shown.",
  unreadable: "A results file exists, but this page cannot read its format.",
  ready: "Measured on frozen test data. The Distillation page has the full comparison.",
};

export default function Overview() {
  const [set, setSet] = useState<TestSet>("locomo");
  const stats = useLoad(api.stats);
  const health = useLoad(api.health);
  const results = useLoad(api.results);
  const recent = useLoad((signal) => api.audit(5, 0, signal));

  return (
    <>
      <PageHeader
        title="Checked before it is remembered"
        lead="An AI agent with long-term memory can be tricked into remembering something false. SmritiKavach checks every new message first, and holds back the ones that look like an attack."
      />

      {stats.data ? (
        <Pipeline stats={stats.data} tuned={health.data?.settings_tuned} />
      ) : stats.error ? (
        <ErrorNote title="The live counts could not be loaded" message={stats.error} onRetry={stats.reload} />
      ) : (
        <Loading label="Loading live counts" rows={2} />
      )}

      <section className="mt-12" aria-labelledby="key-results">
        <SectionTitle id="key-results" note={results.data ? RESULT_NOTE[resultState(results.data)] : undefined}>
          Measured results
        </SectionTitle>
        {results.error ? (
          <ErrorNote title="The results could not be loaded" message={results.error} onRetry={results.reload} />
        ) : results.data ? (
          <>
            {resultState(results.data) === "ready" && <TestSetPicker value={set} onChange={setSet} />}
            <KeyResults results={results.data} set={set} />
          </>
        ) : (
          <Loading label="Loading results" rows={2} />
        )}
      </section>

      <section className="mt-12" aria-labelledby="recent">
        <SectionTitle id="recent">Latest activity</SectionTitle>
        {recent.error ? (
          <ErrorNote title="The activity could not be loaded" message={recent.error} onRetry={recent.reload} />
        ) : !recent.data ? (
          <Loading label="Loading activity" rows={2} />
        ) : recent.data.items.length === 0 ? (
          <Panel className="p-6">
            <p className="text-soft">
              Nothing has happened yet.{" "}
              <a href={href("chat")} className="font-medium text-accent underline underline-offset-4">
                Send the first message in Chat
              </a>
              .
            </p>
          </Panel>
        ) : (
          <Panel>
            <ul className="divide-y divide-line">
              {recent.data.items.map((entry) => {
                const { label, icon: Icon, threat } = describe(entry.event);
                return (
                  <li
                    key={entry.index}
                    className="grid grid-cols-[1rem_minmax(0,1fr)] items-center gap-x-4 px-6 py-3.5 sm:grid-cols-[1rem_auto_minmax(0,1fr)_auto]"
                  >
                    <Icon aria-hidden className={"size-4 " + (threat ? "text-threat" : "text-soft")} />
                    <span className="font-medium">{label}</span>
                    <span className="col-start-2 text-sm text-soft sm:col-start-auto">
                      {summary(entry.event, entry.payload)}
                    </span>
                    <time dateTime={entry.time} className="col-start-2 text-sm text-soft sm:col-start-auto">
                      {when(entry.time)}
                    </time>
                  </li>
                );
              })}
            </ul>
          </Panel>
        )}
      </section>
    </>
  );
}
