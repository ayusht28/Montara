# Viva guide: Montara

This guide helps you understand and defend the project. Learn the ideas, not the sentences.

- **Numbers.** Measured values come from result files. A value that is missing is marked. Never guess one in the exam.
- **Examples.** Every worked example uses **made-up inputs**. It shows how a formula works and is not a result.
- **Papers.** They are described from their abstracts, as listed in `docs/RELATED_WORK.md`.

## 1. The project

### In one minute

An AI assistant with long-term memory must decide what to remember, and facts change. A large model can judge every message, but it is heavy for a laptop. I trained a small model for the question "is this message worth remembering?". It is called Kabir. It is an open model with 6 layers that I fine-tuned. A larger model, DeBERTa-v3-base, was its teacher. I also trained the same small model without a teacher, to see if the teacher helps. Around the model there is a memory with dates. An old fact is closed, not deleted, so I can ask what was true on a past date. A second model recognises that a new message replaces an old fact. It works on data that I generated but misses short chat messages, so the application uses a simple rule.

### In three minutes

**The experiment.** LoCoMo has ten long conversations and marks which messages are needed for its questions. These marks are my labels. Six conversations are for training, two for validation, two for the test. First I trained a simple word model. Then I trained the teacher and checked that it clearly beats the word model. The teacher gave each training message a soft score. Kabir learned from the soft scores and the labels. Kabir-Base learned from the labels only. Everything else is equal: data, order, seeds, epochs and settings. Then I froze all files and ran the test once.

**The memory.** Each fact has `valid_from` and `valid_to`. The engine can store, merge, link and close. It can archive old facts that nobody uses. The user can undo these steps. Every change goes into a log with a hash chain.

**What is weak.** The relation decision (NEW, SAME, ADDS_DETAIL, REPLACES) has a trained and tested model, but the application does not use it, because it misses short chat messages. A simple rule decides instead. The Chat passed only about half of the conversations in three independent reviews.

### The research questions

| | Question | State |
|---|---|---|
| RQ1 | How much of the teacher's quality does the small student keep, and at what size and CPU speed? | Studied |
| RQ2 | Does distillation beat training on labels alone? | Studied |
| RQ3 | Does a learned relation decision give fewer outdated answers than simple rules? | Partly: yes against the rule, no against "newest wins", on generated data |
| RQ4 | What does each part of the memory add? | Partly: versions help with the past, on generated data |

### Numbers to learn

Values of the students are given <!--NM:runs-->as a mean over 3 seeds<!--/NM-->, with the standard deviation after ±.

| Model | Precision | Recall | F1 | PR-AUC |
|---|---|---|---|---|
| DeBERTa-v3-base (teacher) | <!--NM:teacher-precision-->0.694<!--/NM--> | <!--NM:teacher-recall-->0.589<!--/NM--> | <!--NM:teacher-f1-->0.637<!--/NM--> | <!--NM:teacher-pr-auc-->0.725<!--/NM--> |
| Kabir (distilled) | <!--NM:kabir-precision-->0.645 ± 0.013<!--/NM--> | <!--NM:kabir-recall-->0.654 ± 0.046<!--/NM--> | <!--NM:kabir-f1-->0.649 ± 0.020<!--/NM--> | <!--NM:kabir-pr-auc-->0.714 ± 0.011<!--/NM--> |
| Kabir-Base (no distillation) | <!--NM:base-precision-->0.639 ± 0.024<!--/NM--> | <!--NM:base-recall-->0.651 ± 0.093<!--/NM--> | <!--NM:base-f1-->0.641 ± 0.033<!--/NM--> | <!--NM:base-pr-auc-->0.703 ± 0.010<!--/NM--> |
| Word model (TF-IDF) | <!--NM:words-precision-->0.611<!--/NM--> | <!--NM:words-recall-->0.636<!--/NM--> | <!--NM:words-f1-->0.624<!--/NM--> | <!--NM:words-pr-auc-->0.667<!--/NM--> |

- **RQ1, quality.** <!--NM:rq1-short-->Kabir reaches a test PR-AUC of 0.714 (standard deviation 0.011), the teacher 0.725. This difference is not clear on our test, which does not mean that the two are equal.<!--/NM--> <!--NM:rq1-more-->The interval for the PR-AUC of the teacher minus that of Kabir goes from -0.018 to 0.037. The F1 of the teacher is not higher than that of Kabir: 0.637 against 0.649 (standard deviation 0.020). The interval for this difference goes from -0.040 to 0.016.<!--/NM-->
- **RQ1, cost.** <!--NM:rq1-cost-->Kabir is 8.1 times smaller than the teacher and 5.9 times faster on the CPU of our laptop. Kabir has 22,565,761 parameters and a file of 90.3 MB. The teacher has 183,832,321 parameters and a file of 735.4 MB. One message takes 4.59 ms with Kabir and 27.21 ms with the teacher (median).<!--/NM-->
- **RQ2.** <!--NM:rq2-short-->Kabir reaches a test PR-AUC of 0.714 (standard deviation 0.011), Kabir-Base 0.703 (standard deviation 0.010). The gain is 0.011, about as large as the spread over the seeds, and Kabir is higher for 2 of 3 seeds. This is a small gain on this data, not a proven one.<!--/NM-->
- **How sure is this?** <!--NM:rq2-more-->Our simple rule is only just met: the gain is 0.0110 and the larger standard deviation is 0.0109. The interval for the PR-AUC difference goes from 0.003 to 0.019. It lies above 0, but it covers only the choice of messages. It does not cover the choice of the two test conversations or a new training run. F1 is 0.649 (standard deviation 0.020) for Kabir and 0.641 (standard deviation 0.033) for Kabir-Base. The interval for this difference goes from -0.005 to 0.020, so it is not clear.<!--/NM-->
- **Validation.** <!--NM:on-validation-->On the validation conversations, Kabir and Kabir-Base had almost the same PR-AUC: 0.625 and 0.625 (seed 0), 0.597 and 0.597 (seed 1), 0.637 and 0.640 (seed 2).<!--/NM-->
- **The model in the application.** <!--NM:app-seed-->The application uses seed 2 of Kabir. It had the best validation PR-AUC and was chosen before the test. On the test it reaches a PR-AUC of 0.705, the lowest of the Kabir seeds. We did not change the choice afterwards.<!--/NM-->
- **Possible reasons.** <!--NM:reasons-->There are several possible reasons why the teacher adds little or nothing. We did not test them. There are only 3,433 training messages. The labels are indirect and noisy, and the teacher learned the same noise. In a yes or no task, the labels may already hold most of the information. The temperature and alpha were fixed and not tuned. And the teacher itself is only a little better than the students, so it has little to pass on.<!--/NM-->
- **Against the word model.** <!--NM:word-model-->The word model reaches a test PR-AUC of 0.667 and an F1 of 0.624. In PR-AUC, every run of the neural models is above it. In F1, 1 of 7 neural runs is not above it: Kabir-Base with seed 0.<!--/NM-->
- **Agreement.** <!--NM:agree-->Agreement with the teacher, Kabir against Kabir-Base: same decision 0.907 against 0.891, kappa 0.768 against 0.731, rank correlation 0.893 against 0.872. Kabir is closer to the teacher in all three. This is what distillation should do. It does not by itself make the decisions more correct.<!--/NM-->
- **Teacher check.** <!--NM:teacher-gate-->On validation, the PR-AUC of the teacher is higher than that of the word model by 0.127. The interval from resampled messages goes from 0.074 to 0.177, and the needed gain was 0.03. The teacher passed the check.<!--/NM-->
- **Soft scores.** <!--NM:soft-scores-->The teacher gave a soft score to 3,433 training messages, with 3,432 different values. When 64 of them were scored again one by one, the largest difference was 0.000004. All checks passed.<!--/NM-->

## 2. Key ideas from zero

| Word | Meaning |
|---|---|
| Encoder | A model that reads a text and turns it into numbers. It does not write text |
| Fine-tuning | Continuing the training of an existing model on your own task |
| Logit | The raw output of the model, any number |
| Sigmoid | Turns a logit into a value between 0 and 1 |
| Teacher and student | The large model that gives soft scores, and the small model that learns from them |
| Soft score | The teacher's probability, for example 0.8 instead of "yes" |
| Temperature | Divides the logits, so that extreme probabilities move towards the middle |
| Epoch | One pass over all training messages |
| Seed | A number that fixes the random choices of a run |
| Validation data | Used for choices such as the best epoch |
| Test data | Used once at the end |
| Calibration | Making scores behave more like probabilities |
| PR-AUC | Quality of the ranking when positive cases are rare |
| Embedding | A list of numbers for a text; similar texts have similar numbers |
| Versioned memory | Old values stay, with an end date |

## 3. Formulas with worked examples

All inputs in this chapter are made up.

### Sigmoid and temperature

`σ(z) = 1 / (1 + e^(-z))`, so `σ(0) = 0.5` and `σ(1) = 0.731`.

With temperature we use `σ(z / T)`. A logit of 4 gives 0.982 at T=1, 0.881 at T=2 and 0.731 at T=4. The higher the temperature, the softer the score.

### Distillation loss

`L = alpha × T² × KL(teacher, student) + (1 - alpha) × CE(label, student)`

KL compares two probabilities `q` (teacher) and `p` (student), both after dividing the logits by T:

`KL = q × ln(q / p) + (1 - q) × ln((1 - q) / (1 - p))`

It is 0 if both are equal. CE is `-ln(p)` for label 1 and `-ln(1 - p)` for label 0, without temperature.

**Example** with T = 2, alpha = 0.5 and three messages:

| Message | Teacher logit | Student logit | Label | Teacher at T=2 | Student at T=2 | T² × KL | CE |
|---|---|---|---|---|---|---|---|
| A | 2 | 1 | 1 | 0.7311 | 0.6225 | 0.1054 | 0.3133 |
| B | -3 | -1 | 0 | 0.1824 | 0.3775 | 0.3610 | 0.3133 |
| C | 0 | 2 | 1 | 0.5000 | 0.7311 | 0.4805 | 0.1269 |

The mean of T² × KL is 0.3156. The mean of CE is 0.2512. Half of each gives **L = 0.2834**.

In message C the label says 1, but the teacher is not sure. The soft score tells the student that this is a close case. The label alone cannot say this.

In the real training, messages with label 1 also get a higher weight in CE, because they are fewer.

### Why T²?

A higher temperature makes the learning signal of the KL part smaller. Example: teacher logit 3, student logit 1.

| T | Gradient of KL | Gradient × T² |
|---|---|---|
| 1 | -0.2215 | -0.2215 |
| 2 | -0.0976 | -0.3902 |
| 4 | -0.0293 | -0.4680 |

With T² the signal stays in a similar range, so changing T does not also change the balance with the label loss.

### Calibration and limit

Platt scaling uses two numbers a and b, fitted on validation data: `score = σ(a × z + b)`.

Example: `z = 2, a = 0.8, b = -0.5` gives `σ(1.1) = 0.7503`.

This does not change the order of the messages if a is above 0. So PR-AUC stays the same. The limit is the score with the best F1 on validation.

### Precision, recall, F1 and PR-AUC

- Precision: of the kept messages, how many should be kept?
- Recall: of the messages that should be kept, how many were kept?
- F1 = 2 × precision × recall / (precision + recall)

Example: 12 messages should be kept, 2 should not. The model keeps 8 of the 12 and both of the 2. This gives precision 0.80, recall 0.6667 and F1 0.7273.

For PR-AUC, sort the messages by score. Take the precision at each correct message, then the mean. Example order: correct, wrong, correct, correct, wrong, wrong. The precisions are 1, 2/3 and 3/4, so `(1 + 0.6667 + 0.75) / 3 = 0.8056`.

### Agreement and Cohen's kappa

Example: 10 messages. Both models keep 4, only the student keeps 1 more, and both reject 5. They agree on 9 of 10, so the same decision is 0.90. By chance they would agree on `0.4 × 0.5 + 0.6 × 0.5 = 0.50`. Kappa is `(0.90 - 0.50) / (1 - 0.50) = 0.80`.

### Mean, spread and our rule

Example: three seeds give 0.60, 0.62 and 0.64. The mean is 0.62 and the standard deviation is 0.02. Another model has the mean 0.61. The difference of 0.01 is smaller than the spread, so we do not claim that one is better.

### Similarity, recency and ranking

Cosine similarity compares two vectors. The vectors (0.6, 0.8) and (0.8, 0.6) have similarity 0.96.

Recency is `e^(-age / 30)`, with the age in days. After 30 days recency is 0.3679. It reaches one half at about 20.8 days.

`score = 0.75 × similarity + 0.125 × keep + 0.125 × recency`

| Memory | Similarity | Keep | Age, days | Recency | Score |
|---|---|---|---|---|---|
| A | 0.70 | 0.80 | 30 | 0.3679 | **0.6710** |
| B | 0.60 | 0.90 | 1 | 0.9672 | **0.6834** |

The weights are starting values and were not tuned.

### Dates

A memory counts at time t if `valid_from <= t < valid_to`. Example: Pune is true from 1 March, and Mumbai replaces it on 10 June. A question for 9 June finds Pune. A question for 10 June finds Mumbai. So there is never a gap or a double value on the border.

### Hash chain

`hash_n = SHA-256( canonical_json{index, time, event, payload, prev_hash = hash_(n-1)} )`

Canonical JSON has sorted keys and no extra spaces, so the same data always gives the same hash. The first `prev_hash` is 64 zeros.

Example entry 0: event `memory.stored`, time `2026-01-01T00:00:00.000000+00:00`, id `m1`, and the hash of the text "I moved to Pune".

| Case | Hash starts with |
|---|---|
| Original entry 0 | `d8ada57e2fe97858` |
| Same entry with id changed to `m2` | `3a570fe9f03fd9f4` |

Entry 1 holds the original hash as its `prev_hash`. After the change, the stored hash of entry 0 no longer matches its content, so the check fails at entry 0.

## 4. Likely questions

### Q1. What problem do you solve?
An assistant should remember what matters and stay correct when facts change. I trained a small model for the first decision and built a memory with dates for the second problem.

### Q2. What is memory lifecycle management?
Everything that happens to a memory: it is kept or ignored, merged, extended, replaced, used, archived and perhaps restored.

### Q3. What exactly is finished?
The teacher, Kabir and Kabir-Base for the keep decision, the memory engine with tests, and the application. The relation model was also trained and tested, but only on generated data, and the application does not use it.

### Q4. Did you build Kabir from zero?
No. Kabir is a fine-tuned copy of the open model MiniLM with 6 layers. I added one linear output and trained the whole model on my task.

### Q5. What is knowledge distillation?
A small model learns from the soft scores of a larger one, and not only from the labels. It is a training method. It does not copy the weights of the teacher.

### Q6. Why could a soft score be better than a label?
A label is only 0 or 1. A soft score also shows how sure the teacher is. This can help when labels are rough.

### Q7. When does distillation not help?
For example, when the teacher is not much better than the student, when it only repeats the training labels, or when the small model already learns enough from the labels.

### Q8. Did distillation help here?
<!--NM:rq2-short-->Kabir reaches a test PR-AUC of 0.714 (standard deviation 0.011), Kabir-Base 0.703 (standard deviation 0.010). The gain is 0.011, about as large as the spread over the seeds, and Kabir is higher for 2 of 3 seeds. This is a small gain on this data, not a proven one.<!--/NM--> <!--NM:on-validation-->On the validation conversations, Kabir and Kabir-Base had almost the same PR-AUC: 0.625 and 0.625 (seed 0), 0.597 and 0.597 (seed 1), 0.637 and 0.640 (seed 2).<!--/NM-->

### Q9. Why do you need Kabir-Base?
Without it I could say only that a small model works. I could not say that the teacher was the reason. Kabir-Base differs in one thing only: it has no teacher.

### Q10. How do you know the comparison is fair?
Both get the same messages, the same order, the same seeds, the same number of epochs and the same settings. A test shows that with alpha = 0 the distillation code gives the same model as training on labels only.

### Q11. How do you know that the distillation really happened?
The soft scores are checked: they are finite, not all the same, and match the right messages. The distillation loss falls during training. The teacher's weights do not change. The scores are tied to the hash of the teacher.

### Q12. Why T = 2 and alpha = 0.5?
I chose them once and did not tune them. The project history shows that they were saved before any student was trained. T = 2 softens the scores a little, and alpha = 0.5 gives both losses the same share. Other values might work better.

### Q13. Why multiply by T²?
A higher temperature makes the gradients of the soft part smaller. T² brings them back to a similar size.

### Q14. Why is DeBERTa-v3-base the teacher?
It is a strong open encoder that still fits on my laptop for training. It is much larger than the student, which is what I need for the experiment.

### Q15. Why MiniLM as the student?
It is small, open and has a clear licence. It has 6 layers, so it runs quickly on a CPU.

### Q16. MiniLM is itself distilled. Is that a problem?
No, but I say it. Both Kabir and Kabir-Base start from the same MiniLM, so the comparison stays fair.

### Q17. Why not ask a large language model for each message?
It is slower and heavier, and it gives text instead of a clear score. With an online service, private chats would leave the computer. I did not measure this comparison.

### Q18. Is a neural model needed at all?
<!--NM:word-model-->The word model reaches a test PR-AUC of 0.667 and an F1 of 0.624. In PR-AUC, every run of the neural models is above it. In F1, 1 of 7 neural runs is not above it: Kabir-Base with seed 0.<!--/NM-->

### Q19. Where do the labels come from?
From LoCoMo. A message has label 1 if the dataset marks it as evidence for a question. No AI model gave a label.

### Q20. Is label 0 really "useless"?
No. It means that no question of the dataset needs the message. Some useful messages have label 0, so some counted mistakes are not real mistakes.

### Q21. How large is the test?
Two conversations with <!--NM:test-messages-->1,077<!--/NM--> messages, and <!--NM:test-marked-->319<!--/NM--> of them have label 1. That is many messages but only a few people, so I am careful with general claims.

### Q22. Why split by conversation?
Messages of one conversation share people and stories. If they were in both training and test, the model could profit from having seen them.

### Q23. How do you prevent leakage?
The split is by whole conversation, and training messages with the same text as a validation or test message are removed. The test files are hashed before the test.

### Q24. What was chosen on validation data?
The best epoch, the calibration, the limit, and the seed of Kabir for the application. The test data was used for none of these.

### Q25. Why is PR-AUC your main measure?
Only a minority of the messages has label 1, and the application first needs a good ranking. PR-AUC does not depend on one limit. A random model gets the share of label 1.

### Q26. Why three seeds?
Training has random parts. Three seeds show how much the result moves by chance. Three is still few, so I use a simple rule and not a strong statistical claim.

### Q27. When do you call a difference real?
If it is larger than the larger standard deviation over the seeds. It is a simple rule, not a proof. I also give intervals from resampled messages. The models, data and settings were frozen before the test, but these reading rules were not saved before it, and the report says so. I call a gain proven only if the rule, all seeds and the intervals of both measures agree.

### Q28. Why does the teacher have only one seed?
Training it takes much longer. This is a limit: another teacher could give another Kabir.

### Q29. What is a weakness of your soft scores?
The teacher scored the same messages it was trained on, so it may be too sure there. Scores from a teacher that did not see these messages would be better. That is future work.

### Q30. How do you know the application uses the tested model?
The test saves the hash of the weights. The application compares the hash when it loads the file and stops if it differs.

### Q31. Is the seed in the application the best one?
<!--NM:app-seed-->The application uses seed 2 of Kabir. It had the best validation PR-AUC and was chosen before the test. On the test it reaches a PR-AUC of 0.705, the lowest of the Kabir seeds. We did not change the choice afterwards.<!--/NM-->

### Q32. What happens if the model is missing?
The application refuses new messages with a clear error. It never uses demo rules silently.

### Q33. How does the memory handle a changed fact?
If the relation is REPLACES, the old memory gets an end date and the new one starts. Nothing is deleted. In the real application a simple rule makes this decision. If it does not know the wording, both values stay active.

### Q34. Then why did you build the engine first?
The engine is the part that every relation model needs. It is tested with given relations. The trained model can be connected without changing the memory, but it did not pass the review for the application.

### Q35. Why does the application use a rule and not your relation model?
The model is better on generated pairs, but it misses short messages such as "I moved to Pune". The rule gets these right and closed only one unrelated message in the test. The app labels it as a rule.

### Q36. What do the four relations mean?
NEW is another fact. SAME is the same fact in other words. ADDS_DETAIL gives more detail to a fact that stays true. REPLACES means that the old value is no longer true.

### Q37. What if an old message arrives late?
It never closes a newer memory. It is placed in the past, already closed.

### Q38. Why close instead of delete?
Questions about the past still work, and a wrong decision can be undone. The user can still delete for privacy.

### Q39. How does forgetting work?
A memory is archived only if it is old, unused and has a low keep score. The user confirms the list. An archived memory can be restored.

### Q40. Did you measure forgetting or the ranking?
No. Their limits and weights are starting values. This is written in the limitations.

### Q41. How do you know the engine works?
Automated tests cover all four relations, messages in different orders, dates on the border, undo, and a failure in the middle of a change. Tests show correct behaviour, not good decisions.

### Q42. What is the log good for?
It shows what happened and finds later edits of the database file. It has no secret key, so a person who rewrites everything could rebuild it unless a hash was noted elsewhere.

### Q43. How is your work different from MemLoRA?
MemLoRA distils small language models with adapters for extraction, update and answering. I distil a small classifier for one decision and compare it with the same model without a teacher. MemLoRA covers more. My question is narrower.

### Q44. What is new in your project?
I do not claim a new method. Deciding what to store, dated facts and distillation for memory exist already. My part is a fair comparison and a complete local application, with an open record of the limits.

### Q45. Do Zep and Mem0 not solve this already?
Zep keeps historical relations in a graph, and Mem0 extracts and combines facts. They are larger systems. I do not claim to be better, and I did not compare with them.

### Q46. Is LoCoMo real chat data?
No. Language-model agents wrote it, and people checked and edited it. Real private chats may be different.

### Q47. Did AI write your training data?
Partly. The keep models learn only from LoCoMo messages and labels. The relation models learn from pairs that our program built from sentence templates, and these templates were written with help from Claude. So their scores show only how well they work on generated sentences.

### Q48. How was AI used in the project?
Claude Code helped to write code, tests and drafts of the documents under my direction. This is stated in the report. I am responsible for the content and must be able to explain it.

### Q49. Is the system safe against harmful messages?
That is not the topic. There is a small optional rule that is off by default. It was not measured, and I make no claim.

### Q50. Is the data private?
All models run on the computer, and no chat is sent away. But the database is not encrypted, and there is no login.

### Q51. What would you do next?
Train the relation decision on short chat messages and connect it only if it passes a review. Then test on LongMemEval and use a teacher that did not see the messages it scores.

## 5. Code walkthrough

| File in `src/montara/` | What it does |
|---|---|
| `models/distill.py` | The whole experiment: data, word model, teacher, soft scores, students, freeze, test, and `load_kabir()` |
| `models/losses.py` | The KL part of the loss |
| `models/encoder.py` | The encoder with a linear output; loading and saving |
| `models/dataset.py` | Splitting text into tokens and building repeatable batches |
| `models/calibration.py` | Platt scaling and the limit |
| `memory/engine.py` | Store, merge, link, close, archive, undo and search |
| `memory/relation.py` | Chooses one action from the relation probabilities |
| `memory/forgetting.py` | Chooses which memories to archive |
| `memory/ranking.py` | Similarity, keep score and recency in one score |
| `memory/audit.py`, `memory/state.py` | The hash chain, and the comparison of the memory with the log |
| `memory/demo.py` | Simple rules of the demo mode |
| `memory/llm.py` | The prompt and the local answer |
| `data/sources.py` | Reads LoCoMo and LongMemEval |
| `data/relations.py`, `data/relation_checks.py` | Builds and checks the relation pairs |
| `api/app.py` | All routes and input checks |
| `api/gate.py` | Loads Kabir when it is first needed |

Good tests to read first: `tests/models/test_distill.py` and `tests/memory/test_versions.py`. They show the expected behaviour in short examples.

## 6. What to study first

1. **The story.** Say "In one minute" aloud without reading.
2. **The diagram** of how the teacher trains Kabir. Draw it from memory.
3. **The loss.** Work through the example with three messages by hand.
4. **Why Kabir-Base exists** (Q9 to Q11). This is the heart of the project.
5. **The results** in section 1, with the spread and one honest weakness.
6. **What is not finished** (Q3, Q33 to Q35, Q40). Say it before the examiner asks.
7. **The memory example** with Pune and Mumbai, with dates.
8. **The demo.** Practise it with both windows.
9. **Papers.** Read these in full, because this guide uses only abstracts: Hinton et al. (1503.02531), LoCoMo (2402.17753), MemLoRA (2512.04763) and SLICE-Mem (2610.33015).

If you do not know an answer, say so. Then explain how you would find it.
