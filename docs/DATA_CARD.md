# Data card

Two sets are described here: the messages behind the trained models, and the pairs for the relation decision.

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
| Train | conv-26, 30, 41, 42, 43, 44 | <!--NM:train-messages-->3,433<!--/NM--> | <!--NM:train-marked-->811<!--/NM--> |
| Validation | conv-47, 48 | <!--NM:val-messages-->1,370<!--/NM--> | <!--NM:val-marked-->300<!--/NM--> |
| Test | conv-49, 50 | <!--NM:test-messages-->1,077<!--/NM--> | <!--NM:test-marked-->319<!--/NM--> |

The split is by whole conversation, in file order. <!--NM:data-removed-->2<!--/NM--> training messages were removed because the same text also occurs in validation or test. Hashes of all three files are saved before the test.

**Known weaknesses**

- Only two test conversations, so the result may not hold for other people (gap G10).
- The labels depend on which questions the authors of LoCoMo asked.
- The text is not from real private chats (gap G6).

## 2. Pairs for the relation decision

**No result of a model trained on these pairs is reported yet.**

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
| Train | <!--NM:pairs-train-->6000<!--/NM--> | <!--NM:topics-train-->39<!--/NM--> | <!--NM:hard-train-->0.322<!--/NM--> |
| Validation | <!--NM:pairs-val-->1200<!--/NM--> | <!--NM:topics-val-->12<!--/NM--> | <!--NM:hard-val-->0.323<!--/NM--> |
| Test | <!--NM:pairs-test-->1200<!--/NM--> | <!--NM:topics-test-->12<!--/NM--> | <!--NM:hard-test-->0.301<!--/NM--> |

Hard cases are past facts, temporary changes, plans, jokes, facts about other people, and two facts that are both true.

**Shortcut check.** A word model that sees only the new message reaches a macro-F1 of <!--NM:words-new-->0.482<!--/NM--> on validation; the highest value allowed was <!--NM:words-new-limit-->0.50<!--/NM-->. With only the old memory it reaches <!--NM:words-old-->0.100<!--/NM-->; the limit was <!--NM:words-old-limit-->0.35<!--/NM-->.

**Known weaknesses**

- All text comes from templates, so many pairs share a sentence form with other values. Pairs in one group of four share the old memory.
- The wording is narrower than that of real people.
- "Unused" facts, irony and longer messages are rare or missing.

## 3. Data that is not used for a result

- **LongMemEval** (arXiv 2410.10813, MIT licence) is planned as an outside test. No result comes from it yet.
- **Simulated attacks** from an earlier phase are not used by any model in this report (gap G7).

## Privacy and sharing

No personal data was collected. The dataset text and texts made from it are not in the repository. Please use the data only for research and teaching, not for decisions about people.
