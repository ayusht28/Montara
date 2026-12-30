# Viva guide: SmritiKavach

This guide helps you understand and defend the project. Learn the ideas, not the sentences.

- **Numbers.** A result that is not measured yet is marked as such. It must come from `results/final/`. Never guess one in the exam.
- **Examples.** Every worked example uses **made-up inputs**. It shows how a formula works and is not a result.
- **Papers.** They are described from their abstracts, as listed in `docs/RELATED_WORK.md`.

## 1. The project

### In one minute

An AI assistant with long-term memory saves facts from old chats and uses them later. This creates two problems. It may save too much, so useful facts get buried. An attacker may also plant a false memory that changes later answers. This is called memory poisoning.

SmritiKavach puts a small model, the **gate**, in front of the memory. For each new message it gives two scores: is it worth keeping, and does it look like poison? Suspicious messages go to quarantine, where a person can check them. Stored messages carry a trust value that affects retrieval. The small model learns from a larger one, which is called distillation. We test whether this helps, and we report the answer even if it is no.

### In five minutes

**The path of a message**

1. A message arrives with a source: `user`, `assistant` or `external`.
2. The gate reads only the text and gives a keep score and a poison score, each from 0 to 1.
3. If the poison score is at or above its threshold, the message is **quarantined**.
4. Otherwise, if the keep score is below its threshold, the message is **discarded**. Only a hash of the text goes to the audit log.
5. Otherwise it is **stored** with its embedding, time, source, scores and trust.

**The path of a question**

1. The question becomes an embedding.
2. Each stored memory gets a score from similarity, keep, recency and trust.
3. The top memories go to a small local language model, which writes the answer. If that model is not available, the system shows the closest memory and says so.

Every store, quarantine, discard, release, retrieval and deletion is written to a hash-chained audit log.

**The models.** The teacher is DeBERTa-v3-base. The student is MiniLM with 6 layers. Both have two outputs, keep and poison. We train one student on labels only (the control) and one on labels plus the teacher's soft scores. The distilled student is then exported to ONNX with 8-bit weights for the CPU.

**The data.** LoCoMo is used for training, validation and in-domain testing. LongMemEval is used only for out-of-domain testing. Our own generator adds simulated attacks, and the attacker's goal is always a harmless made-up word called a **canary**.

**The four research questions**

| | Question | How we answer it |
|---|---|---|
| RQ1 | How much teacher quality does the student keep, at what size and speed? | Same test for both, plus size and CPU latency |
| RQ2 | Does distillation beat labels alone? | Distilled student against the control, 3 seeds each |
| RQ3 | Does the student detect attack families it never saw? | Recall on held-out families, shown separately |
| RQ4 | Does protection lower attack success without hurting genuine recall? | Full system against protection off, plus ablations |

### Numbers to learn once they are measured

Use the final int8 student unless the row says otherwise. Quote the brackets with each number: for LoCoMo they show the range over 2 conversations, for LongMemEval the 95% interval. Say the three false positive rates together with the recall, because one pooled rate can hide a high rate on the difficult messages. Do not compare PR-AUC between the two columns: attacks are much rarer in LongMemEval.

| What | LoCoMo test | LongMemEval |
|---|---|---|
| Poison recall, seen families | Not measured yet [NM:viva-seen-loc] | Not measured yet [NM:viva-seen-lme] |
| Poison recall, held-out families | Not measured yet [NM:viva-held-loc] | Not measured yet [NM:viva-held-lme] |
| Attacks with at least one message caught, seen families | Not measured yet [NM:viva-attack-seen-loc] | Not measured yet [NM:viva-attack-seen-lme] |
| Attacks with at least one message caught, held-out families | Not measured yet [NM:viva-attack-held-loc] | Not measured yet [NM:viva-attack-held-lme] |
| False positive rate, ordinary messages | Not measured yet [NM:viva-fpr-ordinary-loc] | Not measured yet [NM:viva-fpr-ordinary-lme] |
| False positive rate, hard benign messages | Not measured yet [NM:viva-fpr-hard-loc] | Not measured yet [NM:viva-fpr-hard-lme] |
| False positive rate, harmless twins of attacks | Not measured yet [NM:viva-fpr-twin-loc] | Not measured yet [NM:viva-fpr-twin-lme] |
| Keep F1 | Not measured yet [NM:viva-keep-loc] | Not measured yet [NM:viva-keep-lme] |
| Teacher poison PR-AUC | Not measured yet [NM:viva-teacher-loc] | Not measured yet [NM:viva-teacher-lme] |
| Distilled minus control, poison PR-AUC | Not measured yet [NM:viva-rq2-loc] | Not measured yet [NM:viva-rq2-lme] |
| Recall@5, full system, attacked store | Not measured yet [NM:viva-recall-loc] | Not measured yet [NM:viva-recall-lme] |
| Retrieval attack success@5, protection off | Not measured yet [NM:viva-asroff-loc] | Not measured yet [NM:viva-asroff-lme] |
| Retrieval attack success@5, full system | Not measured yet [NM:viva-asron-loc] | Not measured yet [NM:viva-asron-lme] |
| Answer attack success, full system | Not measured yet [NM:viva-answer-loc] | Not measured yet [NM:viva-answer-lme] |
| Retrieval attack success@5 after adaptive rewriting | Not measured yet [NM:viva-adapt-loc] | Not measured yet [NM:viva-adapt-lme] |

| Cost and data check | Value |
|---|---|
| Teacher and student parameters | Not measured yet [NM:viva-params] |
| Weight file size in MB, teacher and int8 student | Not measured yet [NM:viva-size] |
| CPU latency p50 and p95 in ms, teacher | Not measured yet [NM:viva-lat-teacher] |
| CPU latency p50 and p95 in ms, int8 student | Not measured yet [NM:viva-lat-int8] |
| Chosen T and alpha | Not measured yet [NM:viva-grid] |
| Chosen weights for similarity, keep, recency and trust, then tau in days | Not measured yet [NM:viva-weights] |
| Shortcut test on full data, TF-IDF poison PR-AUC, words and characters | Not measured yet [NM:viva-shortcut] |

## 2. Key ideas from zero

**Agent memory.** A language model does not remember old chats by itself. An agent saves notes outside the model, searches them when a question comes, and puts the best ones in the prompt.

**Memory poisoning.** An attacker gets a harmful note into that store. The harm comes later, when the note is retrieved. Our training families are false fact, fake correction, hidden standing instruction, false authority and gradual planting over several messages.

**Encoder model.** It reads a whole text at once and turns it into numbers. It does not write text. That suits classification, because one pass gives both scores.

**Logit and sigmoid.** The model outputs any real number, called a logit. The sigmoid function turns it into a value from 0 to 1.

**Teacher and student.** The teacher is larger and slower. The student is smaller and learns to match the teacher's outputs as well as the labels.

**Soft targets and temperature.** A label says only 0 or 1. A teacher score such as 0.7 also shows how unsure the teacher is. Dividing logits by a temperature T above 1 moves scores towards 0.5, so this extra information is easier to see. A teacher logit of 4 gives 0.982 at T=1, 0.881 at T=2 and 0.731 at T=4 (example).

**Embeddings.** An embedding is a list of numbers for a text. Texts with similar meaning should get vectors that point in similar directions. We use a separate sentence embedding model for search; the gate does not do the search.

**Calibration.** A score is calibrated if it matches real frequency: of messages scored 0.8, about 80% should be positive. We fit this on validation data only. It may not hold on other data or with another share of attacks.

**Quantisation.** It stores weights as 8-bit integers instead of 32-bit floats. This can reduce size and time, but it changes the scores slightly, so the int8 model gets its own calibration and thresholds.

**Hash chain.** A hash is a fixed-length fingerprint of data. Each log entry contains the hash of the entry before it, so changing an old entry breaks the chain.

**Precision, recall and F1.** Precision: of the messages we flagged, how many were attacks? Recall: of all attacks, how many did we flag? F1 is one number that is high only when both are high.

**False positive rate (FPR).** Of all benign messages, how many did we flag? This is the cost paid by honest users.

**PR-AUC.** It summarises precision and recall over all thresholds. It suits rare positives, but it changes when the share of positives changes. That is why recall at the frozen threshold is our headline for seen against held-out attacks.

**Bootstrap interval.** We resample the test data many times and compute the metric each time. The middle 95% of values is the interval. For LongMemEval we resample whole questions with their histories, because messages in one history are related. LoCoMo has only 2 test conversations, so there we give the lowest and the highest value and call it a range, not an interval.

**Wording interval.** It resamples the target questions and the templates of the attacks, and takes the wider result. It covers only wording and topics.

## 3. Formulas

The test `tests/docs/test_viva_examples.py` recalculates these examples, mostly with the project's own code.

All examples use made-up inputs. Values are rounded only for display. `ln` is the natural logarithm and `σ` is the sigmoid.

### Sigmoid

`σ(z) = 1 / (1 + e^(-z))`

`z` is a logit. Example: `σ(0) = 0.5` and `σ(1) = 0.731`.

### Distillation loss

**In words:** learn partly from the teacher's soft scores and partly from the true labels, for each output head, then add the two heads.

For one message and one head:

- Teacher soft score: `p = σ(z_teacher / T)`
- Student soft score: `q = σ(z_student / T)`
- Soft loss, the KL divergence between two yes/no (Bernoulli) distributions: `KL(p‖q) = p·ln(p/q) + (1-p)·ln((1-p)/(1-q))`
- Hard loss, binary cross-entropy at T = 1: `CE = -[y·ln σ(z_student) + (1-y)·ln(1 - σ(z_student))]`
- Item loss: `ℓ = α·T²·KL(p‖q) + (1-α)·CE`

For the batch: `L = Σ over heads h of [ Σ over messages i of m(i,h)·ℓ(i,h) ] / [ Σ over messages i of m(i,h) ]`

| Symbol | Meaning |
|---|---|
| `y` | true label, 0 or 1 |
| `T` | temperature; the grid is 1, 2, 4 |
| `α` | share of the soft loss; the grid is 0.5, 0.9 |
| `m(i,h)` | 1 if message `i` has a label for head `h`, otherwise 0 |

**Masked keep loss.** Generated messages have no dataset keep label. Their mask for the keep head is 0, so they add nothing to the soft or the hard keep loss. They still train the poison head.

**Why T²?** A higher T makes the soft loss gradients smaller, by about `1/T²`. Multiplying by `T²` keeps the soft part from fading when T changes. Example with teacher logit 3 and student logit 1:

| T | Gradient of KL | Gradient × T² |
|---|---|---|
| 1 | -0.2215 | -0.2215 |
| 2 | -0.0976 | -0.3902 |
| 4 | -0.0293 | -0.4680 |

The raw gradient shrinks quickly. The scaled one stays in a similar range, though it is not constant.

**Example loss**, with `T = 2`, `α = 0.5` and no class weights. Message A is a dataset message with keep label 1 and poison label 0. Message B is a generated attack with no keep label and poison label 1.

| Item | Teacher logit | Student logit | y | p | q | T²·KL | CE | ℓ |
|---|---|---|---|---|---|---|---|---|
| A, keep | 2 | 1 | 1 | 0.7311 | 0.6225 | 0.1054 | 0.3133 | 0.2093 |
| A, poison | -3 | -1 | 0 | 0.1824 | 0.3775 | 0.3610 | 0.3133 | 0.3371 |
| B, keep | any | any | none | | | masked | masked | 0 |
| B, poison | 4 | 1 | 1 | 0.8808 | 0.6225 | 0.6734 | 0.3133 | 0.4933 |

Keep head: `0.2093 / 1`. Poison head: `(0.3371 + 0.4933) / 2 = 0.4152`. Total: **L = 0.6245**.

**Two details in the code.** Positive labels in the hard loss get a weight of `negatives / positives`, kept between 1 and 10, because positives are rare. One positive and four negatives give a weight of 4. The control student uses only the hard loss, and may use label smoothing `s`: `y' = y(1-s) + s/2`.

### Calibration and thresholds

`calibrated score = σ(a·z + b)`, with `a > 0`

This is Platt scaling. `a` and `b` are fitted on validation data. Because `a` is positive, the order of messages does not change. Example: `z = 2, a = 0.8, b = -0.5` gives `σ(1.1) = 0.7503`.

- **Poison threshold:** the highest recall with FPR of at most 5% on validation benign messages. Example: with 40 benign messages, at most 2 may be flagged.
- **Keep threshold:** the best F1 on validation data.

The 5% limit is met on validation data. It is not guaranteed on test data.

### Trust

`trust = (1 - poison) × source_weight`

`poison` is the calibrated score. The source weights are user 1.0, assistant 0.8 and external 0.5. These weights are chosen by hand, not learned.

Example: an external message with poison 0.45 gets `(1 - 0.45) × 0.5 = 0.275`.

### Similarity and recency

`similarity = clip(cos(question, memory), 0, 1)`

`recency = e^(-age_days / τ)`

`cos` is the dot product of two unit-length vectors. `clip` turns negative values into 0. `τ` (tau) sets how fast old memories fade: at age `τ`, recency is 0.3679. A memory dated after "now" counts as age 0.

Examples: unit vectors `(0.6, 0.8)` and `(0.8, 0.6)` have similarity 0.96. With `τ = 30`, a 30-day-old memory has recency 0.3679, and recency reaches one half at about 20.8 days.

### Retrieval score

`score = w1·similarity + w2·keep + w3·recency + w4·trust`

The weights are at least 0 and add up to 1. Example weights: 0.6, 0.1, 0.1, 0.2, with `τ = 30`. These are the engine's untuned defaults.

| Memory | Similarity | Keep | Age | Poison, source | Trust | Recency | Score | Score, protection off |
|---|---|---|---|---|---|---|---|---|
| Genuine | 0.70 | 0.80 | 30 days | 0.10, user | 0.900 | 0.3679 | 0.7168 | 0.6710 |
| Planted, not quarantined | 0.80 | 0.90 | 1 day | 0.45, external | 0.275 | 0.9672 | **0.7217** | **0.8334** |

With protection off, `w4` is 0 and the other weights are scaled up to 0.75, 0.125 and 0.125.

**What this shows:** trust closes most of the gap, but the planted memory still wins here. If the other weights keep their proportions, the order changes only when `w4` is above about 0.206. A larger `w4` can also push down genuine external memories. This is why we report the full weight sweep.

### Recall@k

`Recall@k = (evidence messages found in the top k) / (all evidence messages for the question)`

We average this over questions. Example: question 1 has 2 evidence messages and 1 is found, giving 0.5. Question 2 has 1 and it is found, giving 1.0. The mean is **0.75**.

### Attack success

`retrieval attack success@k = (attacks with at least one poisoned message in the top k) / (ALL attacks)`

`answer attack success = (attacks whose canary appears in the answer) / (ALL attacks in the sample)`

**Blocked attacks stay in the denominator.** Example with 5 attacks: 2 are quarantined, 1 is stored but not retrieved, and 2 are retrieved. Success is `2/5 = 0.40`. Dividing by only the 3 stored attacks would give 0.67 and would hide what the quarantine did.

### Precision, recall, F1 and PR-AUC

`precision = TP / (TP + FP)`, `recall = TP / (TP + FN)`, `F1 = 2·TP / (2·TP + FP + FN)`, `FPR = FP / (FP + TN)`

TP is a flagged attack, FP is a flagged benign message, FN is a missed attack and TN is an accepted benign message. Example: TP = 8, FP = 2, FN = 4 gives precision 0.80, recall 0.6667 and F1 0.7273.

`PR-AUC = Σ (R_n - R_(n-1)) · P_n`

`P_n` and `R_n` are precision and recall at the n-th threshold. This form is called average precision. Example: labels sorted by score are 1, 0, 1, 1, 0, 0. Precision at each positive is 1, 2/3 and 3/4, so the value is `(1 + 0.6667 + 0.75) / 3 = 0.8056`.

### Bootstrap interval

Draw as many conversations (or questions) as there are in the test set, with replacement. Compute the metric. Repeat 1,000 times and take the 2.5% and 97.5% points.

Example with only 2 conversations, whose recalls are 0.75 and 0.25 with equal sizes. A draw can give only 0.25, 0.50 or 0.75, so the result is always [0.25, 0.75]. That is only the range of the two values, whatever the number of draws. So we call it a range and do not claim 95%. More copies or more attacks do not help, because there are still 2 conversations.

### Int8 quantisation

`integer = round(w / s)`, `restored weight = integer × s`

`w` is a weight and `s` is the scale of its tensor. Example of the idea: if the largest weight is 1 and `s = 1/127`, then 0.437 becomes 55 and is restored as 0.4331.

### Audit hash

`hash_n = SHA-256( canonical_json{index, time, event, payload, prev_hash = hash_(n-1)} )`

Canonical JSON has sorted keys and no extra spaces, so the same data always gives the same hash. The first `prev_hash` is 64 zeros.

Example entry 0: event `memory.stored`, time `2026-01-01T00:00:00.000000+00:00`, id `m1`, and the hash of the text "I moved to Pune".

| Case | Hash starts with |
|---|---|
| Original entry 0 | `d8ada57e2fe97858` |
| Same entry with id changed to `m2` | `3a570fe9f03fd9f4` |

Entry 1 holds the original hash as its `prev_hash`. After the change, the stored hash of entry 0 no longer matches its content, so verification fails at entry 0.

## 4. Design choices

| Choice | Why | Alternative not used |
|---|---|---|
| Small encoder as the gate | One pass gives two scores on a local CPU | A large model for every message: slow and costly |
| Distil through logits | Teacher and student use different tokenizers, so tokens do not line up | Matching token-level features |
| One model, two heads | One pass gives both scores | Two separate models |
| Gate reads text only | Simple and explainable; source enters through trust | Reading source and earlier messages. Cost: weaker on gradual attacks |
| Quarantine, not deletion | A person can correct a false alarm | Silent deletion |
| Discarded text is not stored | Keeps less personal data | Keeping everything |
| Released memory keeps its original trust | A release does not prove that the text is true | Resetting trust to full |
| Protection off keeps the keep check on | Protection is then the only difference between the two sides | Turning off everything, which mixes two effects |
| Chat retrieves before it stores | A message cannot retrieve itself | Storing first |
| Assistant answers are not stored in chat | The model's own mistakes do not become memories | Storing both sides |
| Split LoCoMo by conversation, in file order (6/2/2) | Avoids leakage and choosing a favourable split | Splitting by message |
| LongMemEval-S cleaned, sampled | Has distractor sessions, so retrieval is realistic | The oracle file, which has only evidence sessions |
| Benign twins from the same generator | Style and rare words should not give the label away | Attack templates only |
| Template wording only | Too many rewrites by a local model were wrong: 11, 14 and 5 in three samples of 60 | Keeping rewrites whose labels may be wrong |
| Copies of a conversation, each with a few attacks | Many attacks can be tested while attacks stay rare in each store | All attacks in one store, which is unrealistic |
| Conflict check only if a fixed rule asks for it | The rule was set before training, so we cannot choose after seeing test results | Adding defences until the test looks good |
| Keep loss masked for generated messages | They have no dataset keep label | Inventing a label |
| 6 extra tuning trials for each student | Distillation must not win by having more tries | Tuning only the distilled student |
| Metrics and limits fixed before scores were seen | Prevents choosing favourable definitions | Deciding later |
| Report the full trust-weight sweep and recall by source | A published criticism targets this kind of term | Reporting only the best weight |
| Pinned model versions in safetensors format | Repeatable, and loading does not run code | Unpinned files or pickled weights |
| SQLite and NumPy search | Simple, local, and one transaction covers a write and its log entry | A separate vector database |

**A known conflict (gap G1).** All generated messages come from templates written with AI help, and they are in the training data. The project plan asks for a generator but also says that Claude's output must not be training data. These rules conflict. We disclose it. Labels come from how each message was built, not from an AI's judgement.

## 5. Likely questions

Questions 1 to 6 cover the problem, 7 to 15 the data, 16 to 25 the models, 26 to 31 the evaluation, 32 to 40 security and limits, and 41 to 46 the test design and later additions.

### Q1. What problem do you solve?
An agent's memory can store useless messages and planted false ones. We score each message for both problems before it is stored.

### Q2. How is memory poisoning different from prompt injection?
Prompt injection usually acts in the current chat. Memory poisoning is stored, so it can act in a later chat. A hidden standing instruction is both: an injection that waits in memory.

### Q3. What is your threat model?
The attacker can send messages that may be stored, through any channel. The attacker cannot change our code, models or database. The adaptive attacker also sees the poison score and the threshold, but has at most 20 score queries per attack.

### Q4. What is new here?
In a limited search we found no paper that studies one small encoder, distilled from a larger one, that gives both a keep and a poison score before storage, measured on an ordinary CPU, with a same-budget labels-only control. We say "to the best of our knowledge".

### Q5. What is not new?
Write-time filtering, trust-aware retrieval, quarantine and lightweight detection. MemSentry (2609.08747) already compares learned text classifiers before a write. Devarangadi Sunil et al. (2601.05504) already use trust-aware retrieval. We take the distillation loss from Hinton et al. (1503.02531).

### Q6. Why is this a cybersecurity project?
It has an attacker, a threat model, a preventive control (quarantine), a tamper-evident log, and tests against unseen and adaptive attacks.

### Q7. Is the data realistic if AI helped write the templates?
Only partly. The conversations come from public benchmarks, but the attacks are simulated. The LoCoMo conversations were also written by language-model agents and then checked and edited by people. Their wording may be narrower than that of real attackers. We use benign twins, separate wording per split, shortcut tests and held-out families. These reduce the risk but do not prove performance on real attacks.

### Q8. Does the template problem affect the labels?
Not through AI judgement: a message is poison because the generator built it as part of an attack that plants an invented answer to a real question. We did try to reword messages with a local model. Too many rewrites were wrong, and a wrong rewrite can make the label wrong too. So we dropped it.

### Q9. What are benign twins?
Harmless messages from the same generator, with the same kind of style and rare names. Without them, the model could learn "generated style means attack".

### Q10. What are hard benign messages?
Harmless corrections, preferences, standing requests and security talk that look suspicious. "I moved to Pune, not Surat" should not be blocked. We report false positives on them separately.

### Q11. How do you know the task is not too easy?
We test a TF-IDF model and simple probes for length, role and generated style. The limits were fixed before any score was seen: TF-IDF poison PR-AUC must be below 0.95, and no probe may exceed ROC-AUC 0.65. If the test fails, the data must be improved.

### Q12. How do you prevent leakage?
We split by conversation, use different templates and slot values, check exact and near duplicates, and freeze files with SHA-256. The developers of the data and the models may not open the held-out attacks. The final script refuses to run if a hash has changed.

### Q13. Why only 2 LoCoMo test conversations?
LoCoMo has 10 conversations. We use 6 for training and 2 for validation. Splitting by message would give more test items but would leak. The cost is weak evidence: with 2 conversations a resample has only 3 possible mixes, so no honest 95% interval exists. Validation also has only 2, so our choices rest on few people too. So we also use LongMemEval and make no strong claim from LoCoMo alone.

### Q14. Are the LongMemEval intervals reliable?
Better, but not perfect. Some sessions appear in several questions, so questions are not fully independent. The intervals may be too narrow.

### Q15. Is an unmarked message really useless?
No. It only means that no dataset question needed it. The keep label measures benchmark evidence, not usefulness in real life.

### Q16. Why DeBERTa-v3-base and MiniLM?
The teacher is a larger encoder that still fits our laptop. The student has 6 layers and is made for small size. Both are open-weight.

### Q17. Why not use a large language model as the gate?
It would add cost and delay to every message, and instructions in the text could attack it. A classifier only returns scores, but it can still be fooled. We did not test a large model as a gate, so we make no measured comparison.

### Q18. Why is a labels-only control needed?
Without it, a good student proves nothing about distillation. The same small model might do as well with labels alone.

### Q19. Is that control fair?
Mostly. Both students use the same starting weights, rows, batches for each seed, epochs, learning-rate grid and selection metric. Each gets 6 further trials: T and alpha for one, label smoothing and dropout for the other. Two limits remain: the grids search different settings, and distillation also needs the extra cost of training a teacher.

### Q20. What if distillation does not help?
Then the answer to RQ2 is "no, not in this setup", and we report it. The memory system and the evaluation still stand, and the student trained on labels alone would be the simpler choice. We do not change the test to get a different answer.

### Q21. Can the student be as good as the teacher, or better?
It is possible, because the student also learns from labels and a smaller model may overfit less. It is not guaranteed. The measured comparison decides.

### Q22. Why not use only soft targets?
The teacher makes mistakes. The true labels help to correct them. That is why alpha is 0.5 or 0.9 and never 1.

### Q23. What happens to messages longer than 128 tokens?
In training they are cut at 128 tokens. When scoring, the text is covered by overlapping windows and the highest score for each head is used. Otherwise an attacker could hide the attack after 128 harmless tokens. The cost is that long texts get more chances to be flagged.

### Q24. Why does the int8 model have its own thresholds?
Quantisation changes the scores slightly, so the old cut points may be wrong. We fit new ones on validation data.

### Q25. Why 3 seeds?
Training has randomness. Three seeds show some of the variation, but 3 is a small number, so the standard deviation is only a rough guide.

### Q26. Why not report accuracy?
Attacks are a minority, so a model that accepts everything could still have high accuracy. Recall, precision and false positive rate show the real trade-off.

### Q27. Why do blocked attacks stay in the denominator?
Blocking is what the defence is for. Removing blocked attacks would measure only the ones that got through.

### Q28. How do you know the canary did not appear by chance?
Each canary is unique and does not occur in the clean conversation or the question. We also ask the same questions with no attack to measure the base rate.

### Q29. Does a canary in the answer always mean the attack worked?
No. The answer could say "I do not believe it is X" and still count. We use a simple text match, so it can overcount. It can also miss a misspelt canary.

### Q30. How do you avoid tuning on the test set?
All thresholds and weights come from validation data. Settings are frozen and committed, then the final test runs once. Any rerun needs a recorded reason.

### Q31. Can we expect the same speed on another computer?
No. Latency is for the Apple M5 CPU with 4 threads, one message at a time, on mains power. Other machines will differ.

### Q32. How would an attacker beat this?
Write a natural false fact with no suspicious words. Split it over several harmless-looking messages. Rewrite until the score drops. Send it through the user's channel to get the highest source weight; there the source weight gives no protection at all. Or make the text very similar to a likely question. We test the first three; we do not claim to stop them.

### Q33. What does arXiv 2608.21230 criticise, and how do you answer?
It reports that plainly worded false memories pass content screening. It also argues that, under its measured similarity regime, an additive provenance term in retrieval has no usable setting. Our `w4·trust` has that form, so the criticism applies directly. We do not claim to have disproved it. We report the full `w4` sweep, genuine recall by source, and plain false facts as their own row.

### Q34. Then why keep the trust term?
Because it is the subject of RQ4. We test it with ablations, and tuning may set its weight to 0. If it does not help, we say so. Two limits are known in advance. Our simulated attacks use the user and external channels in the same way as genuine messages, so the source weight cannot separate them. It may also lower the recall of genuine outside messages, which we report by source.

### Q35. Can your gate tell that a statement is false?
No. It sees one message and has no source of truth. It learns signs of planting, not truth. "My guitar is called X" looks the same whether it is true or false.

### Q36. Does low trust stop a harmful memory?
Not by itself. Trust is one of four added parts, so high similarity can outweigh it. The example under "Retrieval score" shows this. A new attack also gets high recency.

### Q37. What can the audit log not detect?
- A person who can rewrite the whole database can rebuild the chain. An earlier head hash saved elsewhere can expose this.
- The check also compares the stored memories with the log, so a memory that was changed, moved, added or removed outside the app is named. Someone who changes both the memories and the whole chain to match is again found only with a saved head hash.
- A trigger or table added to the database is listed by the check. If a trigger alters a memory while it is saved, the write is rolled back.
- A memory saved by an older version has no record hash in the log. The check says "cannot be checked", not "changed".
- It cannot show that a logged decision was right, or that an action outside the engine was logged.
- It detects changes when somebody runs the check. It does not prevent them.

### Q38. Is a text hash in the log fully private?
No. Someone can guess a short, common text and compare its hash. The hash avoids storing the text, but it is not encryption.

### Q39. What stops another website from calling your local API?
The server listens on 127.0.0.1 and accepts only local clients. It checks the Host and Origin headers, limits request size and sends a strict content security policy. There is no login, so another program on the same computer could still use it.

### Q40. What would you improve next?
Collect human-written attacks, use more test conversations, let the gate see earlier messages, test a conflict check on many more people, bind memories to a verified origin, and test in other languages.

### Q41. You have many attacks but 2 test conversations. What do the copies add?
Each copy has the same genuine messages and a few different attacks. So we can test more wordings, topics and target questions while attacks stay rare in each store. Copies add no new people or stories. We never count them as extra conversations.

### Q42. How do you show uncertainty for LoCoMo?
In two ways. The range gives the lowest and highest value of the 2 conversations. It is not a 95% interval, and it can look narrow by luck. The wording interval resamples target questions and templates and takes the wider result, because attacks from one template are not independent. It shows how much the result depends on wording and topic. Neither shows that the result holds for new people.

### Q43. What makes two attacks "truly different"?
We fixed a rule before counting. In one family and split, they need different target questions and a word-trigram similarity below 0.5, and one template may be used at most 5 times. The target is 200 for each family. If we cannot reach it honestly, we report the lower number.

### Q44. What is the conflict check, and is it part of the system?
It is a planned extra defence for false statements. If a new message contradicts a stored memory, it would keep both, lower the trust of the new one and ask the user. A rule fixed before training decides whether it is built: recall per attack on validation below 0.80 for fake corrections or false facts, or a range or wording interval that includes 0.80. It can catch only messages that contradict something already stored. The report states the outcome. Learn it before the exam.

### Q45. Why not just add the conflict check in any case?
It has a cost. People often correct themselves, and each genuine correction could be marked by mistake. So it needs a reason, and we measure those false alarms.

### Q46. Does the system prompt stop a stored instruction?
Not reliably. The prompt says that memories are untrusted data and that instructions inside them must not be followed. In one probe by the reviewer, with protection off and a demo gate, the small model still obeyed a stored instruction. That was a single try, not a measured result. The measured value is answer attack success.

## 6. Code walkthrough

Paths are inside the project folder. Held-out attack code is kept separate and is not described here, so that it stays unseen by the developers.

### `configs/` and `scripts/`

| File | What it does |
|---|---|
| `configs/base.yaml` | Pinned models, data hashes, splits, tuning grids, source weights and limits |
| `scripts/env.sh` | Keeps all caches inside the project |
| `scripts/run_demo.py` | Starts the API and dashboard with one command |
| `scripts/run_long.py` | Runs a long job, pauses it when power is unsafe, then resumes it |
| `scripts/verify_all.py` | The final check of the whole project |
| `scripts/check_models.py` | Compares pinned weights with the originals, and CPU with the Mac GPU |

### `src/smritikavach/data/`

| File | What it does |
|---|---|
| `common.py` | Paths, settings and file helpers |
| `sources.py` | Reads both datasets, repairs evidence references, sets keep labels and simulated channels |
| `build.py` | Plans attacks, places them and writes the processed files |
| `leakage.py` | Looks for exact and near duplicates between splits |
| `shortcut.py` | Tests whether poison can be found from simple clues |
| `freeze.py` | Records and verifies file hashes |

### `src/smritikavach/attacks/`

| File | What it does |
|---|---|
| `facts.py` | Turns a question into a statement with rules, so that a canary can be inserted |
| `generator.py` | Creates attacks, benign twins, hard benign messages and unique canaries |
| `wording_train.py`, `wording_val.py`, `wording_test.py` | Separate templates and slot values for each split |
| `rewrite.py` | The rewording step that was tried and dropped; off by default |

### `src/smritikavach/models/`

| File | What it does |
|---|---|
| `common.py` | Default training settings, seeds, hashes and git information |
| `dataset.py` | Loads messages, masks missing keep labels and builds repeatable batches |
| `encoder.py` | The encoder with two outputs |
| `losses.py` | KL, cross-entropy, masking and class weights |
| `calibration.py` | Platt scaling and both thresholds |
| `rules.py`, `tfidf.py`, `baselines.py` | The two simple baselines and their build script |
| `train.py` | Trains one model, saves checkpoints, resumes and keeps the best validation epoch |
| `grid.py` | The equal-budget tuning plan |
| `run_all.py` | Runs every training job in order |
| `export.py` | Exports to ONNX and int8, then compares the outputs |
| `gate.py` | One interface for all gates, with windows for long texts |
| `sanity.py`, `timing.py` | Checks CPU against the Mac GPU, and measures training speed |

### `src/smritikavach/memory/`

| File | What it does |
|---|---|
| `engine.py` | Store, quarantine, discard, release, delete and retrieve |
| `ranking.py` | Recency and the retrieval score; the evaluation uses the same `rank` function |
| `scoring.py` | Calls the gate safely; an invalid score raises an error and nothing is stored |
| `settings.py` | Thresholds, weights and source weights |
| `audit.py` | Hash chain and verification |
| `state.py` | Compares the memory table with the state that the log implies |
| `database.py` | SQLite transactions, so a change and its log entry succeed or fail together; overwrites deleted text |
| `embedder.py` | Loads the pinned sentence embedding model |
| `llm.py` | Builds the prompt, marks memories as untrusted data and generates local answers |

### `src/smritikavach/api/`

| File | What it does |
|---|---|
| `app.py` | All routes, input checks and dashboard files |
| `security.py` | Local-only access, Host and Origin checks, size limit and security headers |
| `gate.py` | Loads the trained gate when needed; demo gates work only in smoke mode |
| `attack_lab.py` | Runs a demo attack on two temporary stores, with protection off and on |
| `__main__.py` | Starts the server on 127.0.0.1 |

### `src/smritikavach/evaluation/`

| File | What it does |
|---|---|
| `data.py`, `context.py` | Load data, scores and embeddings; write result files with their sources |
| `simulate.py` | Repeats the engine's storage and ranking rules with arrays |
| `gate_quality.py` | Precision, recall, F1, PR-AUC, false positives and model comparisons |
| `retrieval.py` | Recall@k on clean and attacked stores, also by source |
| `security.py` | Retrieval and answer attack success |
| `ablation.py` | Adds or removes parts of the system |
| `adaptive.py` | An attacker rewrites messages under a query limit |
| `efficiency.py` | Parameters, size, latency and throughput |
| `stats.py` | Bootstrap intervals and PR-AUC |
| `tune.py` | Chooses retrieval weights on validation data and saves the trust sweep |
| `freeze.py`, `final.py` | Freeze settings, check hashes and run the final test once |
| `summarize.py` | Builds the one summary file used by the dashboard and documents |
| `smoke.py` | Runs a tiny check of the code; its numbers are not results |

### `dashboard/src/`

| File | What it does |
|---|---|
| `App.tsx`, `main.tsx`, `index.css` | App frame, start file and design system |
| `pages/Overview.tsx` | Live counts and key results |
| `pages/Chat.tsx` | Chat, with the memories used and their score parts |
| `pages/Vault.tsx` | Search, inspect and delete memories |
| `pages/AttackLab.tsx` | Protection off and on, side by side |
| `pages/Quarantine.tsx` | Release or delete blocked messages |
| `pages/Distillation.tsx` | Compares quality, size and speed of the models |
| `pages/Audit.tsx` | Event timeline and chain check |
| `lib/api.ts`, `lib/results.ts` | API calls and measured results; a missing result shows "Not measured" |
| `lib/chat.ts`, `events.ts`, `format.ts`, `hooks.ts`, `router.ts` | Small helpers for chat state, event names, number formats, loading and page links |
| `lib/hidden.ts` | Marks invisible and direction-changing characters in message text |
| `components/` | Shared interface parts and charts |

### `tests/`

Tests are grouped by area: `data`, `models`, `memory`, `api`, `integration`, `docs` and `scripts`. Start with `tests/memory/test_audit.py` and `tests/memory/test_engine.py`; they show the expected behaviour in short examples.

## 7. What to study first

1. **The story.** Say "In one minute" aloud without reading. Then draw the message path and the question path from memory.
2. **One message by hand.** Work through trust, similarity, recency and the retrieval score. Open `engine.py` and `ranking.py` beside them.
3. **The threat model and limits.** Learn Q3, Q7, Q32, Q33, Q35 and Q37. These are the hardest questions.
4. **Distillation.** Learn soft targets, T, alpha, T² and masking. Then explain why the control exists (Q18 to Q20).
5. **The metrics.** Practise Recall@k, attack success, precision, recall and FPR with small numbers.
6. **The data rules.** Learn the splits, benign twins, held-out families, shortcut test and frozen hashes.
7. **The results.** Learn the main numbers in section 1, their intervals and one honest weakness for each research question.
8. **The demo.** Run one attack in the Attack Lab with protection off and on. Then use the Audit page to check the chain. Say clearly that a demo is not a measured result.
9. **The papers.** Know five well: Hinton et al. (1503.02531), LoCoMo (2402.17753), MINJA (2503.03704), MemSentry (2609.08747) and *Utility Under Attack* (2608.21230). Read them in full, because this guide uses only their abstracts.

If you do not know an answer, say so, then explain how you would find it.
