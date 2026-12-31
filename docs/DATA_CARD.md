# Data card

Two sets are described here: the messages behind the trained models, and the pilot pairs for the relation decision.

## 1. Messages for "worth remembering"

| | |
|---|---|
| Source | LoCoMo, arXiv 2402.17753, 10 conversations |
| Origin of the text | Written by language-model agents, then checked and edited by people. Not real private chats |
| Language | English |
| Licence | CC BY-NC 4.0: no commercial use, credit needed |
| Label 1 | The message is evidence for at least one question of the dataset |
| Label 0 | No question of the dataset needs it. This does not mean "useless" |
| Who labelled | The authors of LoCoMo. No AI model of this project gave a label |
| Input of the models | The text of one message, without speaker, time or earlier messages |
| Built by | `python -m smritikavach.models.distill data` |

| Split | Conversations | Messages | Label 1 |
|---|---|---|---|
| Train | conv-26, 30, 41, 42, 43, 44 | Not measured yet [NM:train-messages] | Not measured yet [NM:train-marked] |
| Validation | conv-47, 48 | Not measured yet [NM:val-messages] | Not measured yet [NM:val-marked] |
| Test | conv-49, 50 | Not measured yet [NM:test-messages] | Not measured yet [NM:test-marked] |

The split is by whole conversation, in file order. Not measured yet [NM:data-removed] training messages were removed because the same text also occurs in validation or test. Hashes of all three files are saved before the test.

**Known weaknesses**

- Only two test conversations, so the result may not hold for other people (gap G10).
- The labels depend on which questions the authors of LoCoMo asked.
- The text is not from real private chats (gap G6).

## 2. Pilot pairs for the relation decision

**No model has been trained on these pairs yet.** They were built to test the method.

| | |
|---|---|
| Content | An old memory, a new message and one of four labels: NEW, SAME, ADDS_DETAIL, REPLACES |
| Origin | A program fills templates. The templates were written with help from Claude, an AI assistant (gap G1) |
| Label | Follows from how the pair was built. No model judged it |
| Groups | Each old memory has four new messages, one for each label |
| Splits | Different topics, templates and names in each split |
| Built by | `src/smritikavach/data/relations.py` |

| Split | Pairs | Topics | Share of hard cases |
|---|---|---|---|
| Train | Not measured yet [NM:pairs-train] | Not measured yet [NM:topics-train] | Not measured yet [NM:hard-train] |
| Validation | Not measured yet [NM:pairs-val] | Not measured yet [NM:topics-val] | Not measured yet [NM:hard-val] |
| Test | Not measured yet [NM:pairs-test] | Not measured yet [NM:topics-test] | Not measured yet [NM:hard-test] |

Hard cases are past facts, temporary changes, plans, jokes, facts about other people, and two facts that are both true.

**Shortcut check.** A word model that sees only the new message reaches a macro-F1 of Not measured yet [NM:words-new] on validation; the highest value allowed was Not measured yet [NM:words-new-limit]. With only the old memory it reaches Not measured yet [NM:words-old]; the limit was Not measured yet [NM:words-old-limit].

**Known weaknesses**

- Very small, with few topics.
- The wording is narrower than that of real people.
- "Unused" facts, irony and longer messages are rare or missing.

## 3. Data that is not used for a result

- **LongMemEval** (arXiv 2410.10813, MIT licence) is planned as an outside test. No result comes from it yet.
- **Simulated attacks** from an earlier phase are not used by any model in this report (gap G7).

## Privacy and sharing

No personal data was collected. The dataset text and texts made from it are not in the repository. Please use the data only for research and teaching, not for decisions about people.
