import { ChartNoAxesColumn } from "lucide-react";
import { lazy, Suspense, useState } from "react";
import { MeasureCell, TestSetPicker, UNCERTAINTY_NOTE } from "../components/shared";
import { Empty, ErrorNote, Loading, PageHeader, Panel, SectionTitle, TablePanel } from "../components/ui";
import { api, type Results } from "../lib/api";
import { count, isNumber, NOT_MEASURED, percent } from "../lib/format";
import { useLoad } from "../lib/hooks";
import {
  DEPLOYED,
  experimentConfig,
  gateMetric,
  measure,
  MODELS,
  resultState,
  type Measure,
  type TestSet,
} from "../lib/results";

const ModelBars = lazy(() => import("../components/charts"));

const plain =
  (digits: number, unit = "") =>
  (v: number) =>
    v.toFixed(digits) + unit;

const small = (unit: string) => (v: number) => `${v !== 0 && Math.abs(v) < 1 ? v.toFixed(3) : v.toFixed(1)}${unit}`;
const megabytes = (v: number) => small(" MB")(v / 1e6);

interface Spec {
  title: string;
  axis: string;
  note: string;
  format: (v: number) => string;
  max?: number;
  read: (results: Results, model: string, set: TestSet) => Measure | null;
}

const quality = (title: string, axis: string, note: string, name: string): Spec => ({
  title,
  axis,
  note,
  format: plain(3),
  max: 1,
  read: (results, model, set) => gateMetric(results, model, set, name),
});

const QUALITY: Spec[] = [
  quality("Finding poison", "Poison PR-AUC (0 to 1)", "Higher is better.", "poison.all.pr_auc"),
  quality("Choosing what to keep", "Keep PR-AUC (0 to 1)", "Higher is better.", "keep.pr_auc"),
  quality(
    "Attack types seen in training",
    "Poison recall (0 to 1)",
    "Share of attack messages caught. Higher is better.",
    "poison.seen.recall",
  ),
  quality(
    "Attack types never seen",
    "Poison recall (0 to 1)",
    "Share of attack messages caught. Higher is better.",
    "poison.heldout.recall",
  ),
];

const inMegabytes = (value: Measure | null) => value && { ...value, mean: value.mean / 1e6 };

const COST: Spec[] = [
  {
    title: "Size of the model file",
    axis: "Megabytes (MB)",
    note: "Lower is better.",
    format: small(" MB"),
    read: (results, model) => inMegabytes(measure(results, "efficiency", model, ["weight_bytes"])),
  },
  {
    title: "Time per message",
    axis: "Median CPU latency (ms)",
    note: "Lower is better.",
    format: small(" ms"),
    read: (results, model) => measure(results, "efficiency", model, ["p50_ms"]),
  },
];

const gate = (label: string, name: string, format = plain(3)) => ({
  label,
  format,
  read: (results: Results, model: string, set: TestSet) => gateMetric(results, model, set, name),
});
const cost = (label: string, name: string, format: (v: number) => string) => ({
  label,
  format,
  read: (results: Results, model: string) => measure(results, "efficiency", model, [name]),
});

const TABLE: (Pick<Spec, "format" | "read"> & { label: string })[] = [
  gate("Poison PR-AUC", "poison.all.pr_auc"),
  gate("Poison PR-AUC, generated messages only", "poison_generated.all.pr_auc"),
  gate("Poison F1", "poison.all.f1"),
  gate("Poison precision", "poison.all.precision"),
  gate("Recall, seen attacks", "poison.seen.recall"),
  gate("Recall, unseen attacks", "poison.heldout.recall"),
  gate("Attacks noticed, seen", "poison.seen.recall_per_attack"),
  gate("Attacks noticed, unseen", "poison.heldout.recall_per_attack"),
  gate("False alarms, all harmless", "poison.false_positive_rate.benign_all", percent),
  gate("False alarms, ordinary", "poison.false_positive_rate.benign_ordinary", percent),
  gate("False alarms, hard harmless", "poison.false_positive_rate.benign_hard", percent),
  gate("False alarms, harmless twins", "poison.false_positive_rate.benign_twins", percent),
  gate("Keep PR-AUC", "keep.pr_auc"),
  gate("Keep F1", "keep.f1"),
  cost("Parameters", "parameters", count),
  cost("Model file", "weight_bytes", megabytes),
  cost("CPU latency, p50", "p50_ms", small(" ms")),
  cost("CPU latency, p95", "p95_ms", small(" ms")),
  cost("Messages per second", "throughput_per_second", count),
];

const COST_MODELS = MODELS.flatMap((model) =>
  model.id === DEPLOYED ? [{ id: "student_distilled_onnx_fp32", label: "Distilled, ONNX" }, model] : [model],
);

function Chart({ results, spec, set, models }: { results: Results; spec: Spec; set: TestSet; models: typeof MODELS }) {
  const all = models.map((model) => ({
    label: model.label,
    highlight: model.id.startsWith("student_distilled"),
    value: spec.read(results, model.id, set),
  }));
  const rows = all.filter((row): row is typeof row & { value: Measure } => row.value !== null);
  const missing = all.filter((row) => row.value === null).map((row) => row.label);
  // One chart shows one kind of uncertainty, so an interval is never compared with a deviation.
  const intervals = rows.every((row) => row.value.low !== null && row.value.high !== null);
  const deviations = !intervals && rows.some((row) => row.value.std !== null);
  const spread = intervals ? "95% bootstrap interval" : deviations ? "One standard deviation over seeds" : null;
  const drawn = intervals ? rows : rows.map((row) => ({ ...row, value: { ...row.value, low: null, high: null } }));
  return (
    <Panel className="p-5">
      <figure>
        <figcaption className="mb-4">
          <h3 className="font-semibold">{spec.title}</h3>
          <p className="text-sm text-soft">
            {spec.note}
            {rows.length > 0 && spread && ` Lines on the bars: ${spread}.`}
          </p>
        </figcaption>
        {rows.length === 0 ? (
          <p className="py-4">{NOT_MEASURED}</p>
        ) : (
          <Suspense fallback={<Loading label="Loading chart" rows={2} />}>
            <ModelBars rows={drawn} axisLabel={spec.axis} format={spec.format} max={spec.max} spreadName={spread} />
          </Suspense>
        )}
        {rows.length > 0 && missing.length > 0 && (
          <p className="mt-2 text-sm text-soft">
            {NOT_MEASURED}: {missing.join(", ")}
          </p>
        )}
      </figure>
    </Panel>
  );
}

function ComparisonTable({ results, set }: { results: Results; set: TestSet }) {
  return (
    <TablePanel label="Comparison table, scrollable">
      <table className="w-full min-w-[62rem] text-left">
        <thead className="text-sm text-soft">
          <tr>
            <th scope="col" className="px-5 py-3 font-medium sm:sticky sm:left-0 sm:bg-surface">
              Metric
            </th>
            {MODELS.map((model) => (
              <th key={model.id} scope="col" className="px-3 py-3 text-right font-medium">
                {model.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-line border-t border-line">
          {TABLE.map((row) => (
            <tr key={row.label}>
              <th scope="row" className="px-5 py-2.5 font-medium whitespace-nowrap sm:sticky sm:left-0 sm:bg-surface">
                {row.label}
              </th>
              {MODELS.map((model) => (
                <td key={model.id} className="px-3 py-2.5 text-right whitespace-nowrap tabular-nums">
                  <MeasureCell value={row.read(results, model.id, set)} format={row.format} />
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </TablePanel>
  );
}

function deviceNote(results: Results): string {
  const { device, threads } = experimentConfig(results, "efficiency", DEPLOYED) ?? {};
  const where = typeof device === "string" ? `Measured on ${device}` : "Measured on one computer";
  return `${where}${isNumber(threads) ? ` with ${threads} threads` : ""}, one message at a time. Other computers will give different times.`;
}

const STAGES = [
  { name: "Teacher", text: "DeBERTa-v3 base learns both decisions from the training labels." },
  { name: "Soft scores", text: "Its scores on the training messages show how sure it is, not only yes or no." },
  { name: "Student", text: "A 6-layer MiniLM learns from those scores and the labels together." },
  { name: "Smaller file", text: "The student is stored with 8-bit numbers, so it can run on an ordinary CPU." },
];

export default function Distillation() {
  const results = useLoad(api.results);
  const [set, setSet] = useState<TestSet>("locomo");
  const data = results.data;
  const state = resultState(data);
  return (
    <>
      <PageHeader
        title="Distillation"
        lead="A larger teacher model trains a small student. This page compares their quality, size and speed, next to simpler baselines."
      />

      <ol className="mb-12 grid gap-x-8 gap-y-6 sm:grid-cols-2 lg:grid-cols-4">
        {STAGES.map((stage, index) => (
          <li key={stage.name} className="border-t-2 border-accent pt-3">
            <h2 className="font-semibold">
              {index + 1}. {stage.name}
            </h2>
            <p className="mt-1 text-soft">{stage.text}</p>
          </li>
        ))}
      </ol>

      {results.error ? (
        <ErrorNote title="The results could not be loaded" message={results.error} onRetry={results.reload} />
      ) : !data ? (
        <Loading label="Loading results" />
      ) : state !== "ready" ? (
        <Empty icon={ChartNoAxesColumn} title={NOT_MEASURED}>
          {state === "none"
            ? "The final evaluation has not been run yet. Quality, size and speed for all six models appear here when it is done."
            : state === "not-final"
              ? "The results on this computer are not marked as final, so they are not shown."
              : "A results file exists, but this page cannot read its format."}
        </Empty>
      ) : (
        <>
          <TestSetPicker value={set} onChange={setSet} />
          <section aria-labelledby="quality">
            <SectionTitle id="quality" note="Distilled models have teal bars. All other models are grey.">
              Quality
            </SectionTitle>
            <div className="grid gap-6 lg:grid-cols-2">
              {QUALITY.map((spec) => (
                <Chart key={spec.title} results={data} spec={spec} set={set} models={MODELS} />
              ))}
            </div>
          </section>
          <section aria-labelledby="cost" className="mt-12">
            <SectionTitle id="cost" note={deviceNote(data)}>
              Size and speed
            </SectionTitle>
            <div className="grid gap-6 lg:grid-cols-2">
              {COST.map((spec) => (
                <Chart key={spec.title} results={data} spec={spec} set={set} models={COST_MODELS} />
              ))}
            </div>
          </section>
          <section aria-labelledby="numbers" className="mt-12">
            <SectionTitle
              id="numbers"
              note={`${UNCERTAINTY_NOTE} Recall counts messages. An attack counts as noticed when at least one of its messages is caught. Harmless twins are ordinary messages written in the same style as the attacks.`}
            >All numbers</SectionTitle>
            <ComparisonTable results={data} set={set} />
          </section>
        </>
      )}
    </>
  );
}
