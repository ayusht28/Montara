import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { runnerImport } from "vite";

const root = fileURLToPath(new URL("..", import.meta.url));
const load = async (name) =>
  (await runnerImport(`${root}/src/lib/${name}.ts`, { root, configFile: false, logLevel: "error" })).module;
const { FIXED, METRICS, read, verdict } = await load("distillation");
const { endOfDay, score } = await load("format");

// Made-up numbers with the shape of results/final/distillation.json. They are not results.
const run = (display_name, pr_auc, more = {}) => ({
  display_name,
  test: { precision: 0.5, recall: 0.5, f1: 0.5, pr_auc },
  parameters: 10,
  weight_bytes: 40,
  ...more,
});
function file(distilled, labels, std) {
  const models = { "teacher/seed0": run("T", 0.7), word_model: { test: { precision: 0.1, recall: 0.2, f1: 0.3, pr_auc: 0.4 } } };
  distilled.forEach((v, i) => (models[`kabir/seed${i}`] = run("A", v, i === 1 ? { cpu: { p50_ms: 1, p95_ms: 2, threads: 1 } } : {})));
  labels.forEach((v, i) => (models[`kabir_base/seed${i}`] = run("B", v)));
  const mean = (v) => v.reduce((a, b) => a + b) / v.length;
  const summary = { kabir: { pr_auc: { mean: mean(distilled), std } }, kabir_base: { pr_auc: { mean: mean(labels), std } } };
  return { kind: "final", models, summary };
}

test("only a final file is accepted", () => {
  for (const raw of [null, [], "x", { available: false }, { kind: "smoke", models: { "teacher/seed0": run("T", 1) } }, { kind: "final" }])
    assert.equal(read(raw), null);
});

test("names, seeds and speed come from the file, and gaps stay empty", () => {
  const result = read(file([0.6, 0.8], [0.5, 0.5], 0.1));
  assert.deepEqual(result.rows.map(({ id }) => id), ["teacher", "kabir", "kabir_base", "word_model"]);
  const [teacher, student, base, words] = result.rows;
  assert.equal(student.name, "A");
  assert.deepEqual(student.quality.pr_auc.points, [0.6, 0.8]);
  assert.equal(student.p95, 2); // measured for one seed only
  assert.equal(base.p95, null);
  assert.equal(teacher.quality.pr_auc.std, null);
  assert.equal(words.parameters, null);
  assert.equal(teacher.agreement.kappa, null);
});

test("the sentence follows from the numbers", () => {
  const say = (...args) => verdict(read(file(...args)), "pr_auc");
  assert.match(say([0.7, 0.7], [0.5, 0.5], 0.01), /^PR-AUC: A is higher, 0\.700 against 0\.500.*clearly more than the spread/);
  assert.match(say([0.7139, 0.7139], [0.703, 0.703], 0.0109), /about as large as the spread.*not a proven one/);
  assert.match(say([0.5, 0.5], [0.7, 0.7], 0.01), /^PR-AUC: B is higher/);
  assert.match(say([0.52, 0.52], [0.5, 0.5], 0.05), /not more than the spread.*does not show that either is better/);
  assert.match(say([0.7], [0.5], null), /only one seed/);
  assert.match(say([0.5], [0.5], null), /the same value/);
  assert.equal(verdict(read({ kind: "final", models: { "teacher/seed0": run("T", 1) } }), "f1"), null);
  assert.equal(METRICS.length, 4);
});

test("temperature and alpha are those of configs/base.yaml", () => {
  const part = readFileSync(`${root}/../configs/base.yaml`, "utf8").split(/^distill:/m)[1];
  assert.equal(Number(/^ {2}temperature: ([\d.]+)/m.exec(part)[1]), FIXED.temperature);
  assert.equal(Number(/^ {2}alpha: ([\d.]+)/m.exec(part)[1]), FIXED.alpha);
});

test("a day ends just before the next day, and a missing number is never 0", () => {
  assert.equal(new Date(endOfDay("2026-03-01")).getTime() + 1, new Date("2026-03-02T00:00").getTime());
  for (const bad of ["", "2026-13-45", "1 March"]) assert.equal(endOfDay(bad), null);
  assert.equal(score(null), "Not measured");
  assert.equal(score(Number.NaN), "Not measured");
});
