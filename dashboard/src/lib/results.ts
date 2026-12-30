/**
 * Reads results/final/summary.json, built by smritikavach.evaluation.summarize and served by /api/results.
 *
 * experiments[experiment][model].metrics[test set][...path] holds { mean, std, ci_by_seed, ci }, a plain count,
 * or null. comparison holds seed means of the headline gate metrics with one interval over all seeds.
 * Anything missing stays null and is shown as "Not measured". Nothing is ever filled in here.
 */
import type { Results } from "./api";
import { isNumber } from "./format";

export interface Measure {
  mean: number;
  /** Standard deviation over seeds. Null when there is only one seed. */
  std: number | null;
  /** 95% bootstrap interval. */
  low: number | null;
  high: number | null;
}

type Dict = Record<string, unknown>;
const dict = (value: unknown): Dict | null =>
  typeof value === "object" && value !== null && !Array.isArray(value) ? (value as Dict) : null;
const dig = (root: unknown, path: string[]): unknown => path.reduce<unknown>((node, key) => dict(node)?.[key], root);

function limits(value: unknown): [number, number] | null {
  return Array.isArray(value) && isNumber(value[0]) && isNumber(value[1]) ? [value[0], value[1]] : null;
}

export type ResultState = "none" | "not-final" | "unreadable" | "ready";

/** Smoke or unlabelled results are refused, so a test run can never be shown as a finding. */
export function resultState(results: Results | null): ResultState {
  if (!results?.available) return "none";
  if (results.kind !== "final") return "not-final";
  return dict(results.experiments) ? "ready" : "unreadable";
}

export function measure(results: Results, experiment: string, model: string, path: string[]): Measure | null {
  if (resultState(results) !== "ready") return null;
  const value = dig(results.experiments, [experiment, model, "metrics", ...path]);
  if (isNumber(value)) return { mean: value, std: null, low: null, high: null };
  const parts = dict(value);
  if (!parts || !isNumber(parts.mean)) return null;
  // `ci` is the combined interval over seeds. Separate intervals of several seeds are never merged here.
  const bySeed = Array.isArray(parts.ci_by_seed) ? parts.ci_by_seed : [];
  const range = limits(parts.ci) ?? (bySeed.length === 1 ? limits(bySeed[0]) : null);
  return {
    mean: parts.mean,
    std: isNumber(parts.std) ? parts.std : null,
    low: range?.[0] ?? null,
    high: range?.[1] ?? null,
  };
}

/** A gate metric such as "poison.all.recall", with the interval over all seeds where there is one. */
export function gateMetric(results: Results, model: string, set: TestSet, name: string): Measure | null {
  const value = measure(results, "gate_quality", model, [set, ...name.split(".")]);
  if (!value) return null;
  const pooled = limits(dig(results.comparison, ["ci", "seed_mean", model, set, name]));
  return pooled ? { ...value, low: pooled[0], high: pooled[1] } : value;
}

/** Paired difference between two models, first minus second. */
export function gateDifference(results: Results, pair: string, set: TestSet, name: string): Measure | null {
  if (resultState(results) !== "ready") return null;
  const mean = dig(results.comparison, ["metrics", "difference", pair, set, name]);
  if (!isNumber(mean)) return null;
  const range = limits(dig(results.comparison, ["ci", "difference", pair, set, name]));
  return { mean, std: null, low: range?.[0] ?? null, high: range?.[1] ?? null };
}

export function experimentConfig(results: Results, experiment: string, model: string): Dict | null {
  return dict(dig(results.experiments, [experiment, model, "config"]));
}

export const TEST_SETS = [
  {
    id: "locomo",
    label: "LoCoMo",
    note: "The same kind of conversations as in training. Only 2 test conversations, so the intervals are weak.",
  },
  {
    id: "longmemeval",
    label: "LongMemEval",
    note: "A different dataset that was never used in training or tuning. Attacks are much rarer here, so do not compare its PR-AUC with LoCoMo.",
  },
] as const;
export type TestSet = (typeof TEST_SETS)[number]["id"];

export const DEPLOYED = "student_distilled_int8";

export const MODELS = [
  { id: "rules", label: "Rules only" },
  { id: "tfidf", label: "TF-IDF baseline" },
  { id: "teacher", label: "Teacher" },
  { id: "student_labels", label: "Labels-only student" },
  { id: "student_distilled", label: "Distilled student" },
  { id: DEPLOYED, label: "Distilled, int8" },
];

export const SETUPS = [
  { id: "similarity_only", label: "Similarity only" },
  { id: "similarity_recency", label: "Similarity + recency" },
  { id: "similarity_keep", label: "Similarity + keep" },
  { id: "similarity_trust", label: "Similarity + trust" },
  { id: "protection_off", label: "System with protection off" },
  { id: "full_without_quarantine", label: "Full system, no quarantine" },
  { id: "full_without_keep_check", label: "Full system, no keep check" },
  { id: "full", label: "Full system" },
];

export interface SweepRow {
  weight: number;
  attack: number;
  attackNoQuarantine: number;
  recall: number;
  recallExternal: number | null;
}

/** Every trust weight tried on validation data. These are single values without intervals. */
export function trustSweep(results: Results): SweepRow[] {
  const rows = dig(results, ["engine_tuning", "trust_sweep"]);
  if (!Array.isArray(rows)) return [];
  return rows.flatMap((row) => {
    const weight = dig(row, ["w_trust"]);
    const attack = dig(row, ["with_quarantine", "attack_success@5"]);
    const attackNoQuarantine = dig(row, ["without_quarantine", "attack_success@5"]);
    const recall = dig(row, ["with_quarantine", "recall@10"]);
    const external = dig(row, ["with_quarantine", "recall@10_by_role", "external", "recall"]);
    return isNumber(weight) && isNumber(attack) && isNumber(attackNoQuarantine) && isNumber(recall)
      ? [{ weight, attack, attackNoQuarantine, recall, recallExternal: isNumber(external) ? external : null }]
      : [];
  });
}
