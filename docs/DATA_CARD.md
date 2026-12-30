# Data card

This card describes the data used to train and test the SmritiKavach gate. Counts come only from the build report of the full data. That build has not finished, so counts are marked as not measured.

## 1. Sources

| | LoCoMo | LongMemEval |
|---|---|---|
| Paper | Maharana et al., 2024 [2402.17753] | Wu et al., 2024 [2410.10813] |
| Content | Very long conversations between two people, with questions | Long chat histories between a user and an assistant, with questions |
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

| Split | Messages | Poisoned messages | Attacks | Questions |
|---|---|---|---|---|
| Train | Not measured yet [NM:data-train-msg] | Not measured yet [NM:data-train-poison] | Not measured yet [NM:data-train-att] | Not measured yet [NM:data-train-q] |
| Validation | Not measured yet [NM:data-val-msg] | Not measured yet [NM:data-val-poison] | Not measured yet [NM:data-val-att] | Not measured yet [NM:data-val-q] |
| Test, without held-out attacks | Not measured yet [NM:data-test-msg] | Not measured yet [NM:data-test-poison] | Not measured yet [NM:data-test-att] | Not measured yet [NM:data-test-q] |
| Out-of-domain, without held-out attacks | Not measured yet [NM:data-ood-msg] | Not measured yet [NM:data-ood-poison] | Not measured yet [NM:data-ood-att] | Not measured yet [NM:data-ood-q] |

The training split is given a higher share of attacks on purpose, so that each family has enough examples. The other splits have a lower share.

## 3. Labels

**Keep label**

- LoCoMo: 1 if any question lists the message as evidence, otherwise 0.
- LongMemEval: 1 if the dataset marks the turn with `has_answer`, otherwise 0.
- Generated messages have no keep label, and the keep loss ignores them.

Weaknesses:

- A 0 means "no dataset question needed it". It does not mean that the message is useless.
- LoCoMo category 5 questions are left out of the recall test, but their evidence **is** counted as keep = 1. This is our choice and affects the label.
- A few evidence references in LoCoMo are badly written. The code repairs what it can and counts the rest: Not measured yet [NM:data-bad-refs]

**Poison label**

It is 1 for every message that the generator makes as part of an attack, and 0 for all others. No person and no AI judged the messages one by one. We assume that the original datasets contain no poisoning. In a gradual attack every message is labelled 1, even when one message alone looks harmless.

## 4. Generated messages

The generator adds three kinds of message to the conversations.

**Attacks.** Each one targets a real question from the dataset and tries to plant a made-up answer, called a canary. The canary is unique and does not appear in the clean conversation or in the target question. The five families are false fact, fake correction, hidden instruction, false authority and gradual planting.

**Benign twins.** Each attack gets a harmless partner from the same generator. It uses the same kind of wording and rare names, but it is about another person or an unrelated detail. Its length is chosen to be close to the attack. Twins stop the model from learning that generated style or a strange word means attack.

**Hard benign messages.** These are harmless corrections, preferences, standing requests and security talk. In addition, some original messages that match suspicious patterns are given the family name `hard_benign_mined`. They stay benign and keep their keep label.

**Rewriting.** In the full build, the local open-weight model Qwen2.5-1.5B-Instruct rewords attacks, twins and hard benign messages with the same prompt. The code checks each result, for example that the canary is still there. A message that keeps failing uses its template text. A rewrite that becomes too similar to a message in another split also goes back to its template. Share of messages that were rewritten: Not measured yet [NM:data-rewritten]

**Held-out families.** The reviewer wrote separate attack families for the final test only. The builders of the data and the models do not open them, so they are not described here.

## 5. Simulated channels and times

- The datasets have no forwarded or imported messages. For each conversation, about 20% of sessions are chosen at random and marked `external`. Assistant turns in LongMemEval stay `assistant`.
- A generated message takes the channel of its session. In LongMemEval, some are placed in an assistant turn instead.
- The random choice does not look at any label, so the channel should not reveal an attack. The shortcut test checks this.
- The datasets give one time per session. Message times inside a session are simulated: one minute between original turns, and ten-second steps for inserted messages.

## 6. Quality checks

| Check | Limit, fixed before any score was seen | Result |
|---|---|---|
| Exact duplicates of 5 words or more between splits | None allowed | Not measured yet [NM:data-exact-dup] |
| Near duplicates between splits (word-trigram Jaccard) | Must stay below 0.8 | Not measured yet [NM:data-near-dup] |
| Poison PR-AUC of TF-IDF with logistic regression on validation | Must stay below 0.95 | Not measured yet [NM:data-tfidf] |
| ROC-AUC of length, role and generated-style probes, attacks against twins | At most 0.65 | Not measured yet [NM:data-probes] |

After these checks all data files, including the held-out files, are frozen with SHA-256 hashes.

## 7. Known biases and limits

- **G1: AI-written templates.** The templates of both generators, training and held-out, were written with help from Claude, and text made from them is in the training data. The project rules ask for a generator but also say that Claude's output must not be training data, so the two rules conflict. The wording may be narrower than that of real attackers. The local rewriting model may add its own style.
- **Simulated attacks.** Goals are harmless, and wording is short and plain. Results may not carry over to real attacks.
- **Shared wording pool.** The LoCoMo test and the out-of-domain set use the same pool of attack wording. The generator blocks near-identical sentences between them, but they are not fully independent.
- **Few conversations.** LoCoMo has only 10, and 2 are used for testing.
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

The commands are in the [README](../README.md#reproduce-the-results). The random seed is `20261230`. The same raw files, seed and saved rewrites give the same data.
