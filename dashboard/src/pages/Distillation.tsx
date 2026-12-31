import { ArrowDown, ArrowUp, ChartNoAxesColumn, Lock } from "lucide-react";
import type { ReactNode } from "react";
import { Badge, Empty, ErrorNote, Loading, PageHeader, Panel, SectionTitle, TablePanel } from "../components/ui";
import { api, ApiError } from "../lib/api";
import {
  AGREEMENT,
  FIXED,
  METRICS,
  read,
  verdict,
  type Distillation as Results,
  type ModelId,
  type ModelRow,
  type Value,
} from "../lib/distillation";
import { count, isNumber, NOT_MEASURED, onDay } from "../lib/format";
import { useLoad } from "../lib/hooks";

type Names = { teacher: string; student: string; base: string };

/* ---------- Diagram ---------- */

function Box({ title, children, strong }: { title: string; children?: ReactNode; strong?: boolean }) {
  return (
    <div
      className={
        "min-w-0 rounded-lg border px-2 py-3 text-center sm:px-4 " +
        (strong ? "border-accent bg-accent-wash" : "border-line bg-raised")
      }
    >
      <p className="text-sm font-semibold wrap-anywhere sm:text-[0.9375rem]">{title}</p>
      {children && <div className="mt-1 text-sm text-soft">{children}</div>}
    </div>
  );
}

const Down = () => <ArrowDown aria-hidden className="mx-auto my-1 size-5 text-soft" />;

/** Lines from one box above to three columns below. */
const Fan = () => (
  <svg aria-hidden className="block h-5 w-full stroke-control" fill="none">
    <line x1="50%" y1="0" x2="50%" y2="100%" />
    <line x1="16.67%" y1="50%" x2="83.33%" y2="50%" />
    <line x1="16.67%" y1="50%" x2="16.67%" y2="100%" />
    <line x1="83.33%" y1="50%" x2="83.33%" y2="100%" />
  </svg>
);

function Diagram({ names }: { names: Names }) {
  const { temperature, alpha } = FIXED;
  return (
    <figure>
      <Panel className="p-3 sm:p-6">
        <div className="mx-auto max-w-3xl">
          <div className="mx-auto max-w-72">
            <Box title="One training message" />
          </div>
          <Fan />
          <div className="grid grid-cols-3 gap-2 sm:gap-4">
            <div className="min-w-0">
              <Down />
              <Box title={names.teacher}>
                <p>Large teacher</p>
                <p className="mt-1.5">
                  <Badge icon={Lock}>Frozen</Badge>
                </p>
              </Box>
              <Down />
              <p className="text-center text-sm">
                <span className="font-medium">Soft scores</span>
                <span className="block text-soft">temperature {temperature}</span>
              </p>
              <Down />
            </div>
            <div className="flex min-w-0 flex-col">
              <Down />
              <Box title="True label">
                <p>Worth remembering: yes or no</p>
              </Box>
              <div aria-hidden className="mx-auto mt-1 w-px flex-1 bg-control" />
              <Down />
            </div>
            <div className="flex min-w-0 flex-col">
              <Down />
              <Box title={names.student} strong>
                <p>Small student</p>
              </Box>
              <div className="flex flex-1 justify-center gap-3 sm:gap-8">
                <div className="flex flex-col text-center text-sm">
                  <div aria-hidden className="mx-auto mt-1 w-px flex-1 bg-control" />
                  <span className="text-soft">its score</span>
                  <Down />
                </div>
                <div className="flex flex-col text-center text-sm font-medium text-accent">
                  <ArrowUp aria-hidden className="mx-auto my-1 size-5" />
                  <span>update</span>
                  <div aria-hidden className="mx-auto mb-1 w-px flex-1 bg-accent" />
                </div>
              </div>
            </div>
          </div>
          <Box title="Loss: how far the student is from both">
            <p>
              {alpha} × {temperature}² × distance to the soft scores + {1 - alpha} × distance to the true label
            </p>
          </Box>
          <p className="mt-3 text-center text-sm">
            Only <strong className="font-semibold">{names.student}</strong> is changed. The teacher stays as it is.
          </p>

          <div className="mt-6 border-t border-line pt-5">
            <p className="mb-3 text-center text-sm font-medium">The same small model without a teacher, for comparison</p>
            <div className="grid items-center gap-1 sm:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)_auto_minmax(0,1fr)] sm:gap-3">
              <Box title="The same messages" />
              <ArrowDown aria-hidden className="mx-auto size-5 text-soft sm:-rotate-90" />
              <Box title={names.base} />
              <ArrowDown aria-hidden className="mx-auto size-5 text-soft sm:-rotate-90" />
              <Box title="Loss: true labels only" />
            </div>
          </div>
        </div>
      </Panel>
      <figcaption className="mt-3 max-w-3xl text-sm text-soft">
        Soft scores say how sure the teacher is, and not only yes or no. Both small models start from the same open model and
        get the same messages, order, seeds and settings. The only difference is the teacher.
      </figcaption>
    </figure>
  );
}

/* ---------- Results ---------- */

const COLOUR: Record<ModelId, string> = {
  teacher: "fill-mark-1",
  kabir: "fill-accent",
  kabir_base: "fill-mark-1",
  word_model: "fill-mark-2",
};

/** One line for each model on a 0 to 1 axis: a dot for each seed, and a line at the mean. */
function Dots({ rows, metric }: { rows: ModelRow[]; metric: (typeof METRICS)[number] }) {
  const at = (value: number) => `${Math.min(1, Math.max(0, value)) * 100}%`;
  return (
    <Panel className="p-5">
      <h3 className="font-semibold">{metric.label}</h3>
      <p className="mb-4 text-sm text-soft">{metric.note}</p>
      <ul className="space-y-3">
        {rows.map((row) => {
          const value = row.quality[metric.id];
          return (
            <li key={row.id} className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-3 text-sm">
              <span className="wrap-anywhere">{row.name}</span>
              <span className="font-semibold tabular-nums">{value ? value.mean.toFixed(3) : NOT_MEASURED}</span>
              <div className="col-span-2 px-1.5">
                <svg aria-hidden className="block h-4 w-full overflow-visible">
                  {value && (
                    <title>{`${row.name}: ${value.points.map((point) => point.toFixed(3)).join(", ")}`}</title>
                  )}
                  <rect width="100%" height="100%" fill="transparent" />
                  <line x1="0" x2="100%" y1="50%" y2="50%" className="stroke-line" />
                  {[0, 0.5, 1].map((tick) => (
                    <line key={tick} x1={at(tick)} x2={at(tick)} y1="25%" y2="75%" className="stroke-line" />
                  ))}
                  {value?.points.map((point, index) => (
                    <circle
                      key={index}
                      cx={at(point)}
                      cy="50%"
                      r="5"
                      className={COLOUR[row.id] + " stroke-surface"}
                      strokeWidth="1.5"
                    />
                  ))}
                  {value && <line x1={at(value.mean)} x2={at(value.mean)} y1="0" y2="100%" className="stroke-ink" strokeWidth="2" />}
                </svg>
              </div>
            </li>
          );
        })}
      </ul>
      <div aria-hidden className="mt-1 flex justify-between text-sm text-soft">
        <span>0</span>
        <span>0.5</span>
        <span>1</span>
      </div>
    </Panel>
  );
}

const Cell = ({ value }: { value: Value | null }) => (
  <td className="px-4 py-3 text-right align-top tabular-nums">
    {value ? (
      <>
        {value.mean.toFixed(3)}
        {value.std !== null && <span className="block text-sm text-soft">±{value.std.toFixed(3)}</span>}
      </>
    ) : (
      <span className="text-sm text-soft">{NOT_MEASURED}</span>
    )}
  </td>
);
const Plain = ({ children }: { children: ReactNode }) => (
  <td className="px-4 py-3 text-right align-top tabular-nums">{children}</td>
);

function Table({ label, head, children }: { label: string; head: string[]; children: ReactNode }) {
  return (
    <TablePanel label={label}>
      <table className="w-full min-w-[40rem]">
        <caption className="sr-only">{label}</caption>
        <thead className="border-b border-line text-sm text-soft">
          <tr>
            {head.map((name, index) => (
              <th key={name} scope="col" className={"px-4 py-3 align-bottom font-medium " + (index === 0 ? "text-left" : "text-right")}>
                {name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-line">{children}</tbody>
      </table>
    </TablePanel>
  );
}

const Name = ({ row }: { row: ModelRow }) => (
  <th scope="row" className="px-4 py-3 text-left align-top font-medium">
    {row.name}
    {row.seeds.length > 0 && (
      <span className="block text-sm font-normal text-soft">
        {row.seeds.length} {row.seeds.length === 1 ? "seed" : "seeds"}
      </span>
    )}
  </th>
);

function Findings({ result }: { result: Results }) {
  const { rows, messages, share, threads, createdAt } = result;
  const models = rows.filter(({ id }) => id !== "word_model");
  const students = rows.filter(({ id }) => id === "kabir" || id === "kabir_base");
  const lines = (["pr_auc", "f1"] as const).map((metric) => verdict(result, metric)).filter((line) => line !== null);
  return (
    <>
      <section aria-labelledby="quality">
        <SectionTitle
          id="quality"
          note={
            <>
              {isNumber(messages) && `${count(messages)} test messages that no model saw in training. `}
              {isNumber(share) &&
                `Only ${(share * 100).toFixed(1)}% of them are worth remembering, so a random order gives a PR-AUC of about ${share.toFixed(3)}. `}
              {createdAt && `Measured on ${onDay(createdAt)}.`}
            </>
          }
        >
          How well each model decides
        </SectionTitle>
        {lines.length > 0 && (
          <Panel className="mb-5 space-y-2 p-5">
            <h3 className="font-semibold">Did the teacher help?</h3>
            {lines.map((line) => (
              <p key={line} className="max-w-3xl">
                {line}
              </p>
            ))}
          </Panel>
        )}
        <div className="mb-5 grid gap-5 lg:grid-cols-2">
          {METRICS.map((metric) => (
            <Dots key={metric.id} rows={rows} metric={metric} />
          ))}
        </div>
        <p className="mb-5 text-sm text-soft">Each dot is one training run (seed). The upright line is the mean.</p>
        <Table label="Quality on the test messages" head={["Model", ...METRICS.map(({ label }) => label)]}>
          {rows.map((row) => (
            <tr key={row.id}>
              <Name row={row} />
              {METRICS.map(({ id }) => (
                <Cell key={id} value={row.quality[id]} />
              ))}
            </tr>
          ))}
        </Table>
        <p className="mt-3 text-sm text-soft">± is the standard deviation over seeds. It is left out where there is one seed.</p>
      </section>

      <section aria-labelledby="cost">
        <SectionTitle
          id="cost"
          note={
            "Time for one message at a time on the processor" +
            (isNumber(threads) ? `, with ${threads} ${threads === 1 ? "thread" : "threads"}` : "") +
            ". Half of the messages were faster than p50, and 95% were faster than p95."
          }
        >
          Size and speed
        </SectionTitle>
        <Table label="Size and speed" head={["Model", "Parameters", "File size", "p50", "p95"]}>
          {models.map((row) => (
            <tr key={row.id}>
              <Name row={{ ...row, seeds: [] }} />
              <Plain>{count(row.parameters)}</Plain>
              <Plain>{isNumber(row.bytes) ? `${(row.bytes / 1e6).toFixed(1)} MB` : NOT_MEASURED}</Plain>
              <Plain>{isNumber(row.p50) ? `${row.p50.toFixed(1)} ms` : NOT_MEASURED}</Plain>
              <Plain>{isNumber(row.p95) ? `${row.p95.toFixed(1)} ms` : NOT_MEASURED}</Plain>
            </tr>
          ))}
        </Table>
      </section>

      <section aria-labelledby="agreement">
        <SectionTitle id="agreement" note="1 is full agreement. For kappa and rank correlation, 0 means no more than chance.">
          Agreement with the teacher
        </SectionTitle>
        <Table label="Agreement with the teacher" head={["Model", ...AGREEMENT.map(({ label }) => label)]}>
          {students.map((row) => (
            <tr key={row.id}>
              <Name row={row} />
              {AGREEMENT.map(({ id }) => (
                <Cell key={id} value={row.agreement[id]} />
              ))}
            </tr>
          ))}
        </Table>
      </section>
    </>
  );
}

type RelationRow = { name: string; test?: unknown; hidden?: unknown };

/** The final test of the second decision. A missing value stays missing. */
function relationRows(raw: unknown): RelationRow[] {
  const at = (...path: string[]) =>
    path.reduce<unknown>((node, key) => (node && typeof node === "object" ? (node as Record<string, unknown>)[key] : undefined), raw);
  if (!at("relation", "models")) return [];
  const mean = (id: string, split: string) => at("relation", "summary", id, split, "macro_f1", "mean");
  const one = (id: string, split: string) => at("relation", "models", id, split, "macro_f1");
  return [
    { name: "Teacher", test: one("teacher/seed0", "test"), hidden: one("teacher/seed0", "hidden") },
    { name: "Kabir, mean of the seeds", test: mean("kabir", "test"), hidden: mean("kabir", "hidden") },
    { name: "Kabir-Base, mean of the seeds", test: mean("kabir_base", "test"), hidden: mean("kabir_base", "hidden") },
    { name: "Word model", test: one("word_model", "test"), hidden: one("word_model", "hidden") },
    { name: "Rule used by this app", test: one("rule", "test"), hidden: one("rule", "hidden") },
  ];
}

function RelationResults({ rows }: { rows: RelationRow[] }) {
  if (rows.length === 0) return null;
  return (
    <section aria-labelledby="relation-results">
      <SectionTitle
        id="relation-results"
        note="Macro-F1. We generated these pairs from templates; they are not real messages. The app keeps the rule, because Kabir misses short chat messages."
      >
        Second decision: does a message replace an old fact?
      </SectionTitle>
      <Table label="Relation decision" head={["Method", "Test pairs", "Hidden pairs"]}>
        {rows.map((row) => (
          <tr key={row.name}>
            <th scope="row" className="px-4 py-3 text-left font-medium">{row.name}</th>
            <Plain>{isNumber(row.test) ? row.test.toFixed(3) : NOT_MEASURED}</Plain>
            <Plain>{isNumber(row.hidden) ? row.hidden.toFixed(3) : NOT_MEASURED}</Plain>
          </tr>
        ))}
      </Table>
    </section>
  );
}

export default function Distillation() {
  const loaded = useLoad(async (signal) => {
    try {
      const raw = await api.distillation(signal);
      return { result: read(raw), relation: relationRows(raw), noRoute: false };
    } catch (cause) {
      if (cause instanceof ApiError && cause.status === 404) return { result: null, relation: [], noRoute: true };
      throw cause;
    }
  });
  const health = useLoad(api.health);
  const result = loaded.data?.result ?? null;
  const name = (id: ModelId) => result?.rows.find((row) => row.id === id)?.name;
  const inUse = health.data?.demo ? undefined : health.data?.model?.display_name;
  const names: Names = {
    teacher: name("teacher") ?? "Teacher",
    student: name("kabir") ?? inUse ?? "Student",
    base: name("kabir_base") ?? "Student, labels only",
  };

  return (
    <>
      <PageHeader
        title="Distillation"
        lead={
          "A large model teaches a small one to decide what is worth remembering." +
          (inUse ? ` ${inUse} makes this decision in the app now.` : "")
        }
      />
      <div className="space-y-12">
        <section aria-labelledby="training">
          <SectionTitle id="training">How the teacher trains the student</SectionTitle>
          <Diagram names={names} />
        </section>
        {loaded.error ? (
          <ErrorNote title="The results could not be loaded" message={loaded.error} onRetry={loaded.reload} />
        ) : !loaded.data ? (
          <Loading label="Loading the results" />
        ) : result ? (
          <Findings result={result} />
        ) : (
          <Empty icon={ChartNoAxesColumn} title="Not measured yet">
            {loaded.data.noRoute
              ? "This version of the API does not deliver the distillation results."
              : "The numbers appear here after the final test has run."}
          </Empty>
        )}
        <RelationResults rows={loaded.data?.relation ?? []} />
      </div>
    </>
  );
}
