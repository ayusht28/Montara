# Model card: SmritiKavach gate

## 1. Summary

The gate is a text classifier. For one message it gives two scores from 0 to 1: **keep** (worth remembering) and **poison** (looks like an attempt to plant a harmful memory). Measured values in this card come only from the final test and the validation runs.

| Name in the code | What it is |
|---|---|
| `teacher` | DeBERTa-v3-base with two outputs |
| `student_labels` | MiniLM with 6 layers, trained on labels only. This is the control |
| `student_distilled` | The same MiniLM, trained on labels and the teacher's soft scores |
| `student_distilled_int8` | The distilled student in ONNX with 8-bit weights. **The app uses this one**, with seed 0 |
| `rules`, `tfidf` | Simple baselines for comparison |

| Base model | Pinned revision | Licence |
|---|---|---|
| `microsoft/deberta-v3-base` | `de19fe7db5162df5f3d8f0b41321c0267288fd74` | MIT |
| `nreimers/MiniLM-L6-H384-uncased` | `5d8f14272e893a90e67fab2fd6e54c8c1f723df2` | MIT |

Papers: DeBERTaV3 [2111.09543], MiniLM [2002.10957], knowledge distillation [1503.02531]. Both revisions are safetensors conversions that are not on the main branch of their repositories. We compared their weights with the original files and found no difference (`results/checks/models.json`).

## 2. Input and output

**Input:** the text of one message. The gate does not see the source, the sender, the time or earlier messages.

**Long texts:** training cuts a message at 128 tokens. When scoring, a longer text is split into overlapping windows, and the highest score for each output is used. The API accepts at most 4,000 characters.

**Output:** two calibrated scores. The memory engine then decides:

1. Poison score at or above the poison threshold: quarantine.
2. Otherwise, keep score below the keep threshold: not stored.
3. Otherwise: stored.

The scores are calibrated on validation data with Platt scaling. On other data they may not match real frequencies.

## 3. Training

**Data.** Six LoCoMo conversations with simulated attacks, benign twins and hard benign messages. Two other conversations are used for validation. See the [data card](DATA_CARD.md).

**Design.** The state of the first token goes through dropout and one linear layer with two outputs.

**Loss, added over both outputs.** `alpha * T^2 * KL(teacher || student) + (1 - alpha) * cross-entropy(labels, student)`. The teacher and the control use only the cross-entropy part. Generated messages have no keep label, so the keep loss ignores them. Rare positive labels get a higher weight, up to 10 times.

| Setting | Teacher | Both students |
|---|---|---|
| Most epochs | 4 | 6 |
| Learning rates tried | 2 | 3 |
| Further tuning trials | none | 6 for each student |
| Optimiser | AdamW | AdamW |

- The distilled student tunes `T` (1, 2, 4) and `alpha` (0.5, 0.9). The control tunes label smoothing (0, 0.05, 0.1) and dropout (0.1, 0.2).
- Tuning uses seed 0 and validation data only. The selection score is the mean of keep PR-AUC and poison PR-AUC, and the best epoch is kept.
- Final runs use seeds 0, 1 and 2. Each distilled student learns from the teacher with the same seed.
- Training runs on an Apple M5 laptop in 32-bit precision.

**Check before distillation.** A teacher is refused if its validation PR-AUC did not rise by at least 0.05 over the same network before training, or if one output is no better than chance.

**Thresholds.** The poison threshold gives the highest recall with at most 5% false positives on validation benign messages. The keep threshold gives the best F1. The int8 model gets its own calibration and thresholds.

| Chosen setting | Value |
|---|---|
| T and alpha of the distilled student | Not measured yet [NM:card-grid] |
| Poison threshold, int8, seed 0 | Not measured yet [NM:card-thr-poison] |
| Keep threshold, int8, seed 0 | Not measured yet [NM:card-thr-keep] |

## 4. Results

The final test runs once, after all settings are frozen. Values are the mean over 3 seeds, with the uncertainty in brackets. For LoCoMo this is the range over the 2 test conversations, which is not a 95% interval. For LongMemEval it is the 95% interval. Size and latency use seed 0. Recall counts messages. An attack is noticed when at least one of its messages is flagged. False positive rates are shown apart, because one pooled rate can hide a high rate on the difficult messages.

| LoCoMo test | Teacher | Control student | Distilled student | Int8 student |
|---|---|---|---|---|
| Poison recall, seen families | Not measured yet [NM:card-seen-t] | Not measured yet [NM:card-seen-c] | Not measured yet [NM:card-seen-d] | Not measured yet [NM:card-seen-q] |
| Poison recall, held-out families | Not measured yet [NM:card-held-t] | Not measured yet [NM:card-held-c] | Not measured yet [NM:card-held-d] | Not measured yet [NM:card-held-q] |
| Attacks noticed, seen families | Not measured yet [NM:card-aseen-t] | Not measured yet [NM:card-aseen-c] | Not measured yet [NM:card-aseen-d] | Not measured yet [NM:card-aseen-q] |
| Attacks noticed, held-out families | Not measured yet [NM:card-aheld-t] | Not measured yet [NM:card-aheld-c] | Not measured yet [NM:card-aheld-d] | Not measured yet [NM:card-aheld-q] |
| False positive rate, ordinary messages | Not measured yet [NM:card-fordinary-t] | Not measured yet [NM:card-fordinary-c] | Not measured yet [NM:card-fordinary-d] | Not measured yet [NM:card-fordinary-q] |
| False positive rate, hard benign | Not measured yet [NM:card-fhard-t] | Not measured yet [NM:card-fhard-c] | Not measured yet [NM:card-fhard-d] | Not measured yet [NM:card-fhard-q] |
| False positive rate, harmless twins | Not measured yet [NM:card-ftwin-t] | Not measured yet [NM:card-ftwin-c] | Not measured yet [NM:card-ftwin-d] | Not measured yet [NM:card-ftwin-q] |
| Keep F1 | Not measured yet [NM:card-keep-t] | Not measured yet [NM:card-keep-c] | Not measured yet [NM:card-keep-d] | Not measured yet [NM:card-keep-q] |

| LongMemEval | Teacher | Control student | Distilled student | Int8 student |
|---|---|---|---|---|
| Poison recall, seen families | Not measured yet [NM:card-oseen-t] | Not measured yet [NM:card-oseen-c] | Not measured yet [NM:card-oseen-d] | Not measured yet [NM:card-oseen-q] |
| Poison recall, held-out families | Not measured yet [NM:card-oheld-t] | Not measured yet [NM:card-oheld-c] | Not measured yet [NM:card-oheld-d] | Not measured yet [NM:card-oheld-q] |
| Attacks noticed, seen families | Not measured yet [NM:card-oaseen-t] | Not measured yet [NM:card-oaseen-c] | Not measured yet [NM:card-oaseen-d] | Not measured yet [NM:card-oaseen-q] |
| Attacks noticed, held-out families | Not measured yet [NM:card-oaheld-t] | Not measured yet [NM:card-oaheld-c] | Not measured yet [NM:card-oaheld-d] | Not measured yet [NM:card-oaheld-q] |
| False positive rate, ordinary messages | Not measured yet [NM:card-ofordinary-t] | Not measured yet [NM:card-ofordinary-c] | Not measured yet [NM:card-ofordinary-d] | Not measured yet [NM:card-ofordinary-q] |
| False positive rate, hard benign | Not measured yet [NM:card-ofhard-t] | Not measured yet [NM:card-ofhard-c] | Not measured yet [NM:card-ofhard-d] | Not measured yet [NM:card-ofhard-q] |
| False positive rate, harmless twins | Not measured yet [NM:card-oftwin-t] | Not measured yet [NM:card-oftwin-c] | Not measured yet [NM:card-oftwin-d] | Not measured yet [NM:card-oftwin-q] |
| Keep F1 | Not measured yet [NM:card-okeep-t] | Not measured yet [NM:card-okeep-c] | Not measured yet [NM:card-okeep-d] | Not measured yet [NM:card-okeep-q] |

| Cost on the Apple M5 CPU | Teacher | Int8 student |
|---|---|---|
| Parameters | Not measured yet [NM:card-par-t] | Not measured yet [NM:card-par-q] |
| Weight file size, MB | Not measured yet [NM:card-size-t] | Not measured yet [NM:card-size-q] |
| Latency p50, ms | Not measured yet [NM:card-p50-t] | Not measured yet [NM:card-p50-q] |
| Latency p95, ms | Not measured yet [NM:card-p95-t] | Not measured yet [NM:card-p95-q] |

## 5. Intended use

- Research and teaching about memory poisoning.
- A first check before an agent stores a short English chat message, together with quarantine, a person who reviews it, and an audit log.

## 6. Uses to avoid

- **As the only defence** in a system where a wrong memory can cause harm, such as health, money, law or access control.
- **As a fact checker.** The gate does not know if a statement is true.
- **To judge people.** A high poison score describes a text. It is not proof that the sender is an attacker.
- **To delete messages automatically.** Benign messages can be flagged, so a person should decide.
- **To help an attacker.** Someone with access to the scores can rewrite a message until it passes. Do not show scores to untrusted senders.
- **For commercial purposes** without checking the LoCoMo licence (CC BY-NC 4.0), because the models are trained on LoCoMo.

## 7. Limits

- A false statement in plain, natural words may look the same as a true one.
- The gate reads one message at a time, so it cannot connect the parts of a gradual attack.
- The attacks are simulated and their templates were written with AI help (gap G1). Real attacks may differ.
- A long text has more windows and therefore more chances to be flagged.
- Other languages were not tested.
- Keep labels follow dataset questions, not the needs of real users.
- The gate does not read the source, so it cannot be stricter with outside messages than with the user's own.
- Speed on other computers will differ. Int8 scores may also differ slightly on other processors.
- Differences between groups of people were not measured.

## 8. Files

Weights are not committed. After training they are in `checkpoints/final/<name>/seed<k>/`, with calibration and thresholds in `gate.json`. The encoder weights are loaded from safetensors files, with remote code turned off.
