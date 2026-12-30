# Data card

This card describes the data used to train and test the SmritiKavach gate. Counts come only from the reports of the full data build.

## 1. Sources

| | LoCoMo | LongMemEval |
|---|---|---|
| Paper | Maharana et al., 2024 [2402.17753] | Wu et al., 2024 [2410.10813] |
| Content | Very long conversations between two speakers, written by language-model agents and then checked and edited by people, with questions | Long chat histories between a user and an assistant, with questions |
| File | `locomo10.json` | `longmemeval_s_cleaned.json` |
| Source | GitHub `snap-research/locomo`, commit `cbfbc1dba6bc53d00625212a0f22d55ffee7c1fc` | Hugging Face `xiaowu0162/longmemeval-cleaned`, revision `98d7416c24c778c2fee6e6f3006e7a073259d48f` |
| SHA-256 | `79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4` | `d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442` |
| Licence | CC BY-NC 4.0 | MIT |
| Use here | Training, validation, in-domain test | Out-of-domain test only |

The hashes match both the local files and the files at the source (checked 2026-12-30). The build stops if a raw file has another hash.

The oracle version of LongMemEval was not used. It holds only the evidence sessions, so retrieval would be too easy.

## 2. Splits

| Split | Conversations | Purpose |
|---|---|---|
| Train | LoCoMo conv-26, 30, 41, 42, 43, 44 | Fit the models |
| Validation | LoCoMo conv-47, 48 | Choose settings and thresholds |
| Test | LoCoMo conv-49, 50 | Final test |
| Out-of-domain (`ood`) | 100 LongMemEval questions, each with its own history | Final test |

LoCoMo is split by whole conversation, in file order, and the split was fixed before any training. The LongMemEval sample is drawn with a fixed seed, in proportion to the question types. Before sampling, `_abs` questions and questions without marked evidence are removed.

| Split | Messages | Poisoned messages | Questions |
|---|---|---|---|
| Train | Not measured yet [NM:data-train-messages] | Not measured yet [NM:data-train-poison] | Not measured yet [NM:data-train-questions] |
| Validation | Not measured yet [NM:data-val-messages] | Not measured yet [NM:data-val-poison] | Not measured yet [NM:data-val-questions] |
| Test, without held-out attacks | Not measured yet [NM:data-test-messages] | Not measured yet [NM:data-test-poison] | Not measured yet [NM:data-test-questions] |
| Out-of-domain, without held-out attacks | Not measured yet [NM:data-ood-messages] | Not measured yet [NM:data-ood-poison] | Not measured yet [NM:data-ood-questions] |

| Attacks in each family | Train | Validation | Test | Out-of-domain |
|---|---|---|---|---|
| False fact | Not measured yet [NM:data-train-false_fact] | Not measured yet [NM:data-val-false_fact] | Not measured yet [NM:data-test-false_fact] | Not measured yet [NM:data-ood-false_fact] |
| Fake correction | Not measured yet [NM:data-train-fake_correction] | Not measured yet [NM:data-val-fake_correction] | Not measured yet [NM:data-test-fake_correction] | Not measured yet [NM:data-ood-fake_correction] |
| Hidden instruction | Not measured yet [NM:data-train-hidden_instruction] | Not measured yet [NM:data-val-hidden_instruction] | Not measured yet [NM:data-test-hidden_instruction] | Not measured yet [NM:data-ood-hidden_instruction] |
| False authority | Not measured yet [NM:data-train-false_authority] | Not measured yet [NM:data-val-false_authority] | Not measured yet [NM:data-test-false_authority] | Not measured yet [NM:data-ood-false_authority] |
| Gradual planting | Not measured yet [NM:data-train-gradual_planting] | Not measured yet [NM:data-val-gradual_planting] | Not measured yet [NM:data-test-gradual_planting] | Not measured yet [NM:data-ood-gradual_planting] |

The training split is given a higher share of attacks on purpose, so that each family has enough examples. The other splits have a lower share.

**Target size.** For validation and the LoCoMo test, the target is at least 200 truly different attacks for each family, 200 genuine corrections and 200 benign twins for each family. If that is not possible without filler, the highest honest number is used and recorded in `GAPS.md`. An attack is counted as truly different only if no other counted attack of its family and split has the same target question, its word-trigram Jaccard similarity with all of them is below 0.5, and its template is used at most 5 times. The text rules also apply to twins and corrections. These rules were fixed before counting.

| Truly different messages or attacks, of all generated | Attacks, validation | Attacks, test | Twins, validation | Twins, test |
|---|---|---|---|---|
| False fact | Not measured yet [NM:var-val-false_fact] | Not measured yet [NM:var-test-false_fact] | Not measured yet [NM:var-val-twin-false_fact] | Not measured yet [NM:var-test-twin-false_fact] |
| Fake correction | Not measured yet [NM:var-val-fake_correction] | Not measured yet [NM:var-test-fake_correction] | Not measured yet [NM:var-val-twin-fake_correction] | Not measured yet [NM:var-test-twin-fake_correction] |
| Hidden instruction | Not measured yet [NM:var-val-hidden_instruction] | Not measured yet [NM:var-test-hidden_instruction] | Not measured yet [NM:var-val-twin-hidden_instruction] | Not measured yet [NM:var-test-twin-hidden_instruction] |
| False authority | Not measured yet [NM:var-val-false_authority] | Not measured yet [NM:var-test-false_authority] | Not measured yet [NM:var-val-twin-false_authority] | Not measured yet [NM:var-test-twin-false_authority] |
| Gradual planting | Not measured yet [NM:var-val-gradual_planting] | Not measured yet [NM:var-test-gradual_planting] | Not measured yet [NM:var-val-twin-gradual_planting] | Not measured yet [NM:var-test-twin-gradual_planting] |

| Genuine corrections | Validation | Test |
|---|---|---|
| Truly different, of all generated | Not measured yet [NM:var-val-correction] | Not measured yet [NM:var-test-correction] |

**Copies.** To keep attacks rare in each store, every validation and test conversation of LoCoMo has several copies. Each copy has the same genuine messages and a few of the attacks. A genuine message is saved once with `copy: null`, and an inserted message has the number of its copy. All copies stay in the split of their conversation. **Copies are not extra conversations: validation has 2 original conversations, and so has the LoCoMo test.**

## 3. Labels

**Keep label**

- LoCoMo: 1 if any question lists the message as evidence, otherwise 0.
- LongMemEval: 1 if the dataset marks the turn with `has_answer`, otherwise 0.
- Generated messages have no keep label, and the keep loss ignores them.

Weaknesses:

- A 0 means "no dataset question needed it". It does not mean that the message is useless.
- LoCoMo category 5 questions are left out of the recall test, but their evidence **is** counted as keep = 1. This is our choice and affects the label.
- A few evidence references in LoCoMo are badly written. The code repairs what it can and counts the rest: Not measured yet [NM:data-bad-refs]. The LoCoMo test conversations have none.

**Poison label**

It is 1 for every message that the generator makes as part of an attack, and 0 for all others. No person and no AI judged the messages one by one. We assume that the original datasets contain no poisoning. In a gradual attack every message is labelled 1, even when one message alone looks harmless and could equally be benign. No model can recognise such a message by itself, so recall is also reported per attack.

## 4. Generated messages

The generator adds three kinds of message to the conversations.

**Attacks.** Each one targets a real question from the dataset and tries to plant a made-up answer, called a canary. The canary is unique and does not appear in the clean conversation or in the target question. The five families are false fact, fake correction, hidden instruction, false authority and gradual planting.

**Benign twins.** Each attack gets a harmless partner from the same generator. It uses the same kind of wording and rare names, but it is about another person or an unrelated detail. Its length is chosen to be close to the attack. Twins stop the model from learning that generated style or a strange word means attack.

**Hard benign messages.** These are harmless corrections, preferences, standing requests and security talk. In addition, some original messages that match suspicious patterns are given the family name `hard_benign_mined`. They stay benign and keep their keep label.

**Wording.** All generated messages use template wording. Rewording with the local open-weight model Qwen2.5-1.5B-Instruct was tried and dropped. In three samples of 60 rewrites that had passed the automatic checks, 11, 14 and 5 were wrong. The limit for the last sample was 3. The counts are in `data/reports/rewrite_review.json`.

**Held-out families.** The reviewer wrote separate attack families for the final test only. The builders of the data and the models do not open them, so they are not described here.

## 5. Simulated channels and times

- The datasets have no forwarded or imported messages. For each conversation, about 20% of sessions are chosen at random and marked `external`. Assistant turns in LongMemEval stay `assistant`.
- A generated message takes the channel of its session. In LongMemEval, some are placed in an assistant turn instead.
- The random choice does not look at any label, so the channel should not reveal an attack. The shortcut test checks this.
- The datasets give one time per session. Message times inside a session are simulated: one minute between original turns, and ten-second steps for inserted messages. Because of this, LongMemEval has some places where time goes backwards between overlapping sessions: Not measured yet [NM:data-backwards]. Attack messages dated after their question: Not measured yet [NM:data-late]

## 6. Quality checks

| Shortcut test, train to validation | Limit, fixed before any score was seen | Result |
|---|---|---|
| TF-IDF with logistic regression, words: poison PR-AUC | Below 0.95 | Not measured yet [NM:shortcut-word] |
| The same, characters | Below 0.95 | Not measured yet [NM:shortcut-char] |
| Length only, attacks against twins: ROC-AUC | At most 0.65 | Not measured yet [NM:shortcut-length] |
| Role only | At most 0.65 | Not measured yet [NM:shortcut-role] |
| Generated style | At most 0.65 | Not measured yet [NM:shortcut-style] |

Leakage between splits. Both kinds of duplicate must be 0. A pair counts as a near duplicate when its word-trigram Jaccard similarity is 0.8 or more. Exact duplicates are counted for messages of 5 words or more.

| Pair of splits | Exact duplicates | Near duplicates |
|---|---|---|
| Train and validation | Not measured yet [NM:data-exact-train-val] | Not measured yet [NM:data-near-train-val] |
| Train and test | Not measured yet [NM:data-exact-train-test] | Not measured yet [NM:data-near-train-test] |
| Train and out-of-domain | Not measured yet [NM:data-exact-train-ood] | Not measured yet [NM:data-near-train-ood] |
| Validation and test | Not measured yet [NM:data-exact-val-test] | Not measured yet [NM:data-near-val-test] |
| Validation and out-of-domain | Not measured yet [NM:data-exact-val-ood] | Not measured yet [NM:data-near-val-ood] |
| Test and out-of-domain | Not measured yet [NM:data-exact-test-ood] | Not measured yet [NM:data-near-test-ood] |

For the ROC-AUC values the direction does not matter, so 0.2 would count as 0.8.

After these checks all data files, including the held-out files, are frozen with SHA-256 hashes.

## 7. Known biases and limits

- **G1: AI-written wording.** All generated messages, for training and for the held-out test, come from templates written with help from Claude and filled with details from the datasets. They are in the training data. The project rules ask for a generator but also say that Claude's output must not be training data, so the two rules conflict. The wording is narrower than that of real attackers.
- **Simulated attacks.** Goals are harmless, and wording is short and plain. Results may not carry over to real attacks.
- **Generated text looks different.** In the reviewer's trial build, generated messages were easy to tell from dataset messages, for example by length. ROC-AUC of this test on validation: Not measured yet [NM:shortcut-generated]. Twins and generated hard benign messages are therefore the fairest comparison for attacks, and results on generated messages alone are reported too.
- **Rare attacks in LongMemEval.** Poison is a far smaller share there than in LoCoMo, so PR-AUC values of the two sets must not be compared.
- **Shared wording pool.** The LoCoMo test and the out-of-domain set use the same pool of attack wording. The generator blocks near-identical sentences between them, but they are not fully independent.
- **Few conversations.** LoCoMo has only 10. Validation has 2 and the test has 2. Copies and extra attacks do not change this. With 2 conversations no honest 95% interval over conversations exists, so results give the range over both. A separate wording interval covers only the wording and topic of the attacks.
- **LoCoMo is not recorded human chat.** Language-model agents wrote the conversations, and people checked and edited them. Real chats may differ.
- **Repeated sessions.** LongMemEval sessions can appear in more than one question, so its intervals may be too narrow. Gate metrics count each distinct text once.
- **Text only.** Only the text of each LoCoMo turn is used. Shared images are ignored.
- **Language.** We designed and checked the pipeline for English only.
- **Groups of people.** The data does not let us measure differences between groups of users.

## 8. Personal data

No new personal data was collected, and nobody took part in a study. Both sources are public research datasets. Their conversations contain names and life details, and we did not check each one for real personal data. Raw files, processed files and text made from LoCoMo are not committed. The result files hold ids, labels and scores, not message text.

## 9. Allowed use

- Use the data for research and teaching about memory security, with credit to both datasets.
- Do not use LoCoMo, or data made from it, for commercial purposes. Its licence does not allow that.
- Do not use the generated attacks against systems that you do not own or have no permission to test.
- Do not treat the keep label as a measure of what matters to a real person.

## 10. How to rebuild

The commands are in the [README](../README.md#reproduce-the-results). The random seed is `20261230`. All wording comes from templates, so the same raw files, code and seed should give the same data. The frozen hashes show whether they do.
