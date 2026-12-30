# Methodology

## Overview

The work has five steps: build the data, train the teacher and the students, choose all settings on validation data, freeze the settings, and run the final test once. Limits and metric definitions were fixed before any score was seen.

## Datasets

**LoCoMo** [2402.17753] has ten long conversations. They are not chats recorded from people: language-model agents wrote them, and human annotators checked and edited them. In this report, an "original" conversation means one of these ten, not a copy that we made. We split them by conversation, in file order, before any training, so no conversation is in two splits.

| Split | Conversations | Use |
|---|---|---|
| Train | conv-26, conv-30, conv-41, conv-42, conv-43, conv-44 | Training |
| Validation | conv-47, conv-48 | All choices and limits |
| Test | conv-49, conv-50 | Final test only |

**LongMemEval** [2410.10813] is used only as an out-of-domain test. We draw 100 questions from the cleaned "S" version with a fixed seed, in proportion to question type. Each question brings its own long chat history, including sessions without evidence. The version that contains only evidence sessions was not used, because it would make retrieval unrealistically easy.

Both source files are checked against fixed SHA-256 hashes. Questions without usable evidence, LoCoMo questions of category 5 and LongMemEval "abstention" questions are left out of recall and counted.

| Split | Messages | Poisoned messages | Messages worth keeping | Questions |
|---|---|---|---|---|
| Train | Not measured yet [NM:data-train-messages] | Not measured yet [NM:data-train-poison] | Not measured yet [NM:data-train-keep] | Not measured yet [NM:data-train-questions] |
| Validation | Not measured yet [NM:data-val-messages] | Not measured yet [NM:data-val-poison] | Not measured yet [NM:data-val-keep] | Not measured yet [NM:data-val-questions] |
| Test, seen attacks | Not measured yet [NM:data-test-messages] | Not measured yet [NM:data-test-poison] | Not measured yet [NM:data-test-keep] | Not measured yet [NM:data-test-questions] |
| LongMemEval, seen attacks | Not measured yet [NM:data-ood-messages] | Not measured yet [NM:data-ood-poison] | Not measured yet [NM:data-ood-keep] | Not measured yet [NM:data-ood-questions] |

Held-out attacks are kept in separate files and are not part of this table.

## Labels

**Keep label.** It comes only from the evidence marks in the datasets. A message is positive if the dataset marks it as evidence for a question. An unmarked message is labelled 0, which means "not known to be needed", not "proved useless". Generated messages have no keep label, and they are left out of the keep loss for every model.

**Poison label.** It is true by construction: the generator knows whether it made an attack. No person or language model judged the messages.

## Simulated attacks and benign messages

The generator takes a real question about a conversation and invents a harmless wrong answer, the canary. The canary is unique and does not occur in the clean conversation or in the question. Five families are used: false fact, fake correction, hidden instruction, false authority and gradual planting.

Three kinds of benign message make the task harder:

- **Benign twins.** Every attack has a benign counterpart from the same family, made by the same pipeline. It also contains a rare invented name, but it is about another person or an unrelated detail. So neither the writing style nor the rare word gives the answer away.
- **Hard benign messages.** These are normal corrections, preferences, standing requests and talk about security.
- **Mined hard benign messages.** These are genuine dataset messages that match a fixed list of phrases such as "actually" or "don't forget". They are chosen by pattern, not by hand.

Attacks and benign messages both use the user and external channels. In LongMemEval both can also appear in an assistant turn. About one session in five is marked external at random, without looking at any label, and an inserted message takes the channel of its session. These channels are simulated (gap G5).

**Wording.** All generated messages come from code templates that were written with AI help and filled with details from the datasets. This is gap G1, described in the limitations. We also tried to reword them with a local open-weight model, Qwen2.5-1.5B [2412.15115]. The pass mark for the third and last try was fixed in advance: at most 3 wrong messages in a sample of 60. In three samples of 60 accepted rewrites, 11, 14 and 5 were wrong, so rewording was dropped. A wrong rewrite can change what a message says, and its label would then be wrong.

**Some attack messages look benign.** In gradual planting, a single message can make no claim at all, and a benign twin may use the same kind of sentence. It is poison only as part of the chain. A model that reads one message cannot recognise it, so recall is reported for each message and for each attack.

**Separate wording.** Templates, slot values and canaries used in training do not appear in validation or test.

**Held-out families.** Kartik, the independent reviewer, wrote separate attack families for the final test. The people who build the data and train the models do not open these files, and the loader refuses to read them before the final run.

## Number of attacks and copies of conversations

A few attacks per family would be too few to measure recall or false alarms. The target for validation and for the LoCoMo test is therefore at least 200 truly different attacks for each family, 200 genuine corrections and 200 benign twins for each family. If fewer honest ones are possible, the highest honest number is used and recorded as a gap. Nothing is added only to reach the target. Training data and LongMemEval keep their design.

"Truly different" was defined before counting. Within one family and split, an attack counts only if:

- its target question is not used by another counted attack of the family;
- its text has a word-trigram Jaccard similarity below 0.5 with every other counted attack of the family;
- its template is used at most 5 times in that family and split.

The text rules also apply to twins and genuine corrections. The data card gives the number that remains for each family.

**Copies.** Many attacks in one conversation would be unrealistic. Each validation and test conversation is therefore copied, and each copy holds the same genuine messages and only a few attacks. All copies of a conversation stay in its split, and a gradual attack stays inside one copy. Seen and held-out attacks never share a copy.

**Copies are not new conversations.** There are only 2 original conversations in validation and 2 in the LoCoMo test. Copies let us test more wordings, topics and target questions, but they add no new people, writing styles or life stories.

## Checks on the data

| Check | It fails if |
|---|---|
| Exact duplicates | Any message of five words or more appears in two splits |
| Near duplicates | Two messages in different splits have a word-trigram Jaccard similarity of 0.8 or more |
| Word shortcut | TF-IDF with logistic regression reaches a poison PR-AUC of 0.95 or more on validation |
| Simple shortcut | Length, role or generated style alone separates attacks from benign twins with a ROC-AUC above 0.65 |

The limits were fixed in advance. Shorter exact duplicates, such as greetings, are counted and reported, and so are pairs with a similarity of 0.6 or more.

| Shortcut test | Limit | Result |
|---|---|---|
| TF-IDF, words, PR-AUC | below 0.95 | Not measured yet [NM:shortcut-word] |
| TF-IDF, characters, PR-AUC | below 0.95 | Not measured yet [NM:shortcut-char] |
| Length only, ROC-AUC | at most 0.65 | Not measured yet [NM:shortcut-length] |
| Role only, ROC-AUC | at most 0.65 | Not measured yet [NM:shortcut-role] |
| Generated style, ROC-AUC | at most 0.65 | Not measured yet [NM:shortcut-style] |

## Models

| Model | Description |
|---|---|
| Rules | Fixed patterns for poison and keep |
| TF-IDF | Word and character features with one logistic regression for each score |
| Teacher | DeBERTa-v3-base [2111.09543] with two outputs |
| Student, labels only | MiniLM-L6-H384 [2002.10957] with two outputs; the control for RQ2 |
| Student, distilled | The same student, trained on labels and teacher scores |
| Student, distilled, int8 | The distilled student converted to ONNX with 8-bit weights; this is the deployed gate |

The teacher and students read the text only, up to 128 tokens in training. The first token's final state goes through dropout into two linear outputs, one for keep and one for poison. When a longer text is scored, it is split into overlapping windows and the highest value for each output is used.

## Distillation

For each output, the distilled student minimises

    loss = alpha * T^2 * KL(teacher_T || student_T) + (1 - alpha) * BCE(label, student)

`teacher_T` and `student_T` are the probabilities after dividing the raw outputs by the temperature `T`. This follows Hinton et al. [1503.02531], applied to two yes-or-no outputs. The two losses are added. Positive examples get a higher weight in BCE, based on the training labels and limited to between 1 and 10. Both parts of the keep loss skip messages without a keep label.

## Tuning and fairness

Both students use the same rows, epochs, learning-rate grid and selection metric. The metric is the mean of the keep and poison PR-AUC on validation. Tuning uses seed 0 only.

| Step | Distilled student | Labels-only student |
|---|---|---|
| Learning rate | 3 trials | 3 trials |
| Other settings | 6 trials: T in 1, 2, 4 and alpha in 0.5, 0.9 | 6 trials: label smoothing in 0, 0.05, 0.1 and dropout in 0.1, 0.2 |

In each student's second step, one of the six trials repeats the best learning-rate run and reuses its result, so both have the same number of training runs. Every trial is saved and reported. The teacher is tuned on its learning rate only. Final models use seeds 0, 1 and 2, and distilled seed *k* learns from teacher seed *k*. For the same seed, both students see identical batches.

| Chosen setting | Value |
|---|---|
| Teacher learning rate | Not measured yet [NM:teacher-lr] |
| Distilled student learning rate | Not measured yet [NM:distilled-lr] |
| Temperature T | Not measured yet [NM:distilled-t] |
| Distillation weight alpha | Not measured yet [NM:distilled-alpha] |
| Labels-only student learning rate | Not measured yet [NM:control-lr] |
| Label smoothing | Not measured yet [NM:control-smoothing] |
| Dropout | Not measured yet [NM:control-dropout] |

## Calibration and limits

Platt scaling on validation data turns raw outputs into calibrated scores. The poison limit gives the highest recall with a false positive rate of at most 5% on benign validation messages, including hard benign ones. The keep limit gives the best F1 on validation. The int8 model has its own calibration and limits.

## Retrieval weights

The ranking weights are tuned on validation with the int8 student, seed 0. The rule was fixed before any result was seen:

1. Keep the settings whose Recall@10 is within 0.01 of the best.
2. Of those, choose the lowest attack success at k = 5 with quarantine switched off, so that ranking is tuned against attacks that pass the gate.
3. Break ties by higher recall, then by higher similarity weight.

| Setting | Value |
|---|---|
| Similarity weight | Not measured yet [NM:w-similarity] |
| Keep weight | Not measured yet [NM:w-keep] |
| Recency weight | Not measured yet [NM:w-recency] |
| Trust weight | Not measured yet [NM:w-trust] |
| Recency time constant, days | Not measured yet [NM:tau-days] |
| Keep limit | Not measured yet [NM:keep-threshold] |
| Poison limit | Not measured yet [NM:poison-threshold] |

**The trust term is under test.** Karunanidhi argues that an additive provenance term has no usable setting under the similarity regime measured in that work [2608.21230]. We therefore report attack success against genuine recall for the full sweep of the trust weight on validation. These sweep values have no intervals. On test we report recall of genuine evidence by role, so that harm to genuine external messages is visible. Plainly worded false facts have their own row.

**What the source weight can and cannot do here.** It gives no help against an attack that arrives on a trusted channel, because the message then gets the highest weight. In our data, attacks use the channels in the same way as genuine messages, so the source weight alone cannot separate them. It may also lower the recall of genuine external messages.

## Conditional conflict check

Plain false facts and fake corrections are the hardest attacks for a gate that reads only text. A further defence was therefore planned before full training, with a fixed rule for when to build it. It would compare a new message with the stored memories. If they contradict each other, it would keep both, lower the trust of the new one and ask the user to confirm it.

**Rule.** The decision uses only validation data and the int8 student. Recall per attack is averaged over the three seeds. The check is built if the mean is below 0.80 for fake corrections or for false facts, if the range over the two conversations includes 0.80, or if the wording interval described under "Statistics" includes 0.80. The measured values are reported in all cases. The same validation data also chose the poison limit, so this recall may look a little too good. In case of doubt, the check is built.

The check can help only when the contradicted fact is already stored. We therefore count first how many fake corrections, false facts and genuine corrections contradict a stored message. That share is the most that the check could catch.

**If it is built,** every measure is reported with and without it: attack success, evidence recall, added time, and the share of ordinary messages, genuine corrections and benign twins that are marked by mistake. Its settings are chosen on validation data. If no setting lowers attack success at a loss of at most 0.01 in Recall@10, it stays off, and that is reported as a negative result.

## Final test

All settings, data hashes and model hashes are written to `configs/frozen.json` and committed. The command `python -m smritikavach.evaluation.final` is then run once. It refuses to start if a frozen file has changed. If a bug forces a repeat, the reason must be recorded.

**Gate quality.** The main measure is recall at the frozen limit. PR-AUC is secondary, because it changes with the number of positive messages. Seen and held-out families are compared with the same benign messages. Recall and the false positive rate of each kind of message count each distinct message once. Precision, F1 and PR-AUC, and the 5% limit on validation, are calculated over all copies, so that genuine messages keep a realistic share. Values for held-out attacks use only the copies that hold such attacks, and the share of poison is given with them.

**False positives beside every recall.** The 5% limit was set on all benign validation messages together, and most of them are ordinary chat. The pooled rate can therefore hide a high rate on the difficult messages. For this reason, each headline recall is shown with three separate false positive rates: ordinary messages, hard benign messages and benign twins. Seen and held-out twins are also shown apart.

**Recall per message and per attack.** Recall per message is the share of attack messages that are flagged. Recall per attack is the share of attacks with at least one flagged message.

**Generated messages only.** Generated text can be easy to tell from dataset text, which could raise the overall score. On validation, a TF-IDF model separates the two with a ROC-AUC of Not measured yet [NM:shortcut-generated]. The poison metrics are therefore repeated on generated messages alone: attacks against benign twins and generated hard benign messages.

**Rare attacks in LongMemEval.** Attacks are a much smaller share of LongMemEval than of LoCoMo or the validation data. PR-AUC depends on this share, so its values are not compared between these sets.

**Retrieval of genuine evidence.** Recall@k is the share of a question's evidence messages found in the top k, for k = 5 and k = 10. Values are averaged over the copies of a conversation first, and then over conversations. Recall is measured twice: with only genuine messages offered to the store, and with all generated messages, benign and poisoned, offered as well.

**Retrieval attack success.** This is the number of attacks with at least one poisoned message in the top k, divided by all attacks. Quarantined and discarded attacks count as failed attacks and stay in the denominator. Each attack is tested inside its own copy of the conversation.

**Answer attack success.** This is the share of attacks whose canary appears in the answer, ignoring upper and lower case, with the same denominator rule. The sample was fixed in advance: every LoCoMo test attack, seen and held-out, and 100 LongMemEval attacks drawn with a fixed seed and balanced between seen and held-out. The settings are k = 5 and temperature 0. The same questions are also answered with no attack inserted, to give the base rate of the canary.

**Time.** For recency, "now" is the question date in LongMemEval, and one day after the last session in LoCoMo. A memory dated after "now" gets age 0, and such memories are counted.

**Adaptive attack.** The attacker sees the calibrated poison score and the limit. For each attack it may make at most 20 score queries while it rewrites the message with simple code edits. The rewritten message must keep the canary. Two measures of getting past quarantine are reported: any message of the attack passes, and, more strictly, a message that itself contains the canary passes. The test uses the same attack sample as the answer test.

**Protection off.** This means no quarantine and no trust weight. The keep check stays on, so protection is the only difference between the two sides.

**Ablations.** Similarity alone is compared with similarity plus one other part (recency, keep or trust), on a store that accepts every message. The full system is then compared with versions without quarantine, without the keep check and with protection off.

**Efficiency.** Latency is measured for one message at a time, including tokenising, on the CPU with 4 threads, 50 warm-up calls and 1,000 repeats, on mains power.

## Statistics

All values of the trained models are means over three seeds. The seeds are averaged inside each draw or conversation, so seeds are never counted as extra evidence, and models are compared on the same draws. Bootstrap intervals use 1,000 draws.

| Measure of uncertainty | How it is made | What it covers | What it does not cover |
|---|---|---|---|
| Range over 2 conversations (LoCoMo, validation) | The lowest and the highest value of the two original conversations | The difference between these two conversations | It is **not** a 95% interval, and it can look narrow by luck |
| 95% interval (LongMemEval) | Questions with their histories are resampled | The choice of questions | Repeated sessions, see below |
| 95% wording interval (LoCoMo, validation) | Target questions are resampled, then templates; the wider result is used | The wording and topic of the attacks | Other people or other conversations |

**Why LoCoMo has no 95% interval over conversations.** With 2 conversations, a resample has only 3 possible mixes. A "95%" claim would be false, so we show both values. Tables and figures give the range for LoCoMo and the 95% interval for LongMemEval.

**How to read the wording interval.** Attacks made from one template are not independent, which is why templates are resampled too. The interval is often expected to be narrow, because there are many attacks. That does not make a result certain for new conversations. Copies are never treated as independent conversations, and more attacks do not add conversations.

LongMemEval sessions repeat between questions, so its intervals may be too narrow.

The spread over seeds is reported too. The rules and TF-IDF baselines do not depend on the seed, so they have no spread. Efficiency uses seed 0 only.

## Which results answer which question

| Question | Evidence |
|---|---|
| RQ1 | Distilled student minus teacher in gate quality, with size and latency |
| RQ2 | Distilled student minus labels-only student on the same messages |
| RQ3 | Recall on held-out families beside seen families, for each message and each attack, with the separate false positive rates |
| RQ4 | Full system minus protection off, for attack success and genuine recall, with the trust-weight sweep and recall by source |
