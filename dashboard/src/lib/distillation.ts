/**
 * Reads results/final/distillation.json, written by smritikavach.models.distill and served by
 * /api/results/distillation. Every number and every name comes from that file. Nothing is filled in here.
 */
import { isNumber } from "./format";

/** Fixed in configs/base.yaml before training. dashboard/tests checks that both places agree. */
export const FIXED = { temperature: 2, alpha: 0.5 };

export const METRICS = [
  { id: "precision", label: "Precision", note: "Of the messages it kept, the share that was worth keeping." },
  { id: "recall", label: "Recall", note: "Of the messages worth keeping, the share that it kept." },
  { id: "f1", label: "F1", note: "One number for precision and recall together." },
  { id: "pr_auc", label: "PR-AUC", note: "How well the scores put messages worth keeping first, at any limit." },
] as const;
export const AGREEMENT = [
  { id: "same_decision", label: "Same decision as the teacher" },
  { id: "kappa", label: "Agreement beyond chance (kappa)" },
  { id: "score_rank_correlation", label: "Rank correlation of the scores" },
] as const;

export type MetricId = (typeof METRICS)[number]["id"];
export type AgreementId = (typeof AGREEMENT)[number]["id"];
export type ModelId = "teacher" | "kabir" | "kabir_base" | "word_model";

export interface Value {
  mean: number;
  /** Standard deviation over seeds. Null with one seed. */
  std: number | null;
  /** One value for each seed. */
  points: number[];
}

export interface ModelRow {
  id: ModelId;
  name: string;
  seeds: number[];
  quality: Record<MetricId, Value | null>;
  agreement: Record<AgreementId, Value | null>;
  parameters: number | null;
  bytes: number | null;
  p50: number | null;
  p95: number | null;
}

export interface Distillation {
  rows: ModelRow[];
  messages: number | null;
  share: number | null;
  threads: number | null;
  createdAt: string | null;
}

type Dict = Record<string, unknown>;
const dict = (value: unknown): Dict =>
  typeof value === "object" && value !== null && !Array.isArray(value) ? (value as Dict) : {};
const number = (value: unknown) => (isNumber(value) ? value : null);

const ORDER: ModelId[] = ["teacher", "kabir", "kabir_base", "word_model"];

/** Null if there is no final result. A smoke or unlabelled file is refused. */
export function read(raw: unknown): Distillation | null {
  const file = dict(raw);
  if (file.kind !== "final") return null;
  const models = dict(file.models);
  const summary = dict(file.summary);
  let threads: number | null = null;
  const rows = ORDER.flatMap((id): ModelRow[] => {
    const runs = Object.entries(models)
      .filter(([key]) => key === id || key.startsWith(`${id}/seed`))
      .map(([key, run]) => ({ seed: Number(key.split("/seed")[1]), run: dict(run) }));
    if (runs.length === 0) return [];
    const timed = dict(runs.map(({ run }) => run.cpu).find(Boolean));
    threads ??= number(timed.threads);
    const value = (part: string, metric: string): Value | null => {
      const points = runs.map(({ run }) => dict(run[part])[metric]).filter(isNumber);
      const overall = dict(dict(summary[id])[metric]);
      const mean = isNumber(overall.mean) ? overall.mean : points.length === 1 ? points[0] : undefined;
      return isNumber(mean) ? { mean, std: number(overall.std), points } : null;
    };
    const pick = <T extends string>(part: string, metrics: readonly { id: T }[]) =>
      Object.fromEntries(metrics.map((metric) => [metric.id, value(part, metric.id)])) as Record<T, Value | null>;
    const first = runs[0]!.run;
    return [
      {
        id,
        name: typeof first.display_name === "string" ? first.display_name : "Word model (no neural network)",
        seeds: runs.map(({ seed }) => seed).filter(isNumber),
        quality: pick("test", METRICS),
        agreement: pick("agreement_with_teacher", AGREEMENT),
        parameters: number(first.parameters),
        bytes: number(first.weight_bytes),
        p50: number(timed.p50_ms),
        p95: number(timed.p95_ms),
      },
    ];
  });
  if (rows.length === 0) return null;
  return {
    rows,
    messages: number(file.test_messages),
    share: number(file.test_share_worth_remembering),
    threads,
    createdAt: typeof file.created_at === "string" ? file.created_at : null,
  };
}

/** One sentence that follows only from the numbers: the difference against the spread over seeds. */
export function verdict(result: Distillation, metric: MetricId): string | null {
  const [a, b] = (["kabir", "kabir_base"] as const).map((id) => result.rows.find((row) => row.id === id));
  const [x, y] = [a?.quality[metric], b?.quality[metric]];
  if (!a || !b || !x || !y) return null;
  const label = METRICS.find(({ id }) => id === metric)!.label;
  const difference = Math.abs(x.mean - y.mean);
  const higher = x.mean >= y.mean ? { row: a, value: x, other: y } : { row: b, value: y, other: x };
  const numbers = `${higher.value.mean.toFixed(3)} against ${higher.other.mean.toFixed(3)}`;
  if (difference === 0) return `${label}: ${a.name} and ${b.name} have the same value.`;
  const lead = `${label}: ${higher.row.name} is higher, ${numbers}, a difference of ${difference.toFixed(3)}.`;
  if (x.std === null || y.std === null)
    return `${lead} There is only one seed, so this can be chance.`;
  const spread = Math.max(x.std, y.std);
  const seeds = `the spread over seeds (${spread.toFixed(3)})`;
  if (difference <= spread)
    return `${lead} This is not more than ${seeds}, so it does not show that either is better.`;
  if (difference < 2 * spread)
    return `${lead} This is about as large as ${seeds}, so it is a small gain on this test and not a proven one.`;
  return `${lead} This is clearly more than ${seeds}.`;
}
