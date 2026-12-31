# System design

## Overview

Montara is one local application. A Python service holds Kabir, the memory engine, the log and the API. A web dashboard, served by the same process, is the user interface.

<!-- figure: system -->

<!-- caption: Parts of the application -->
| Part | Job | Technology |
|---|---|---|
| Kabir | Scores each message: worth remembering? | PyTorch on the CPU |
| Embedder | Turns text into a vector for search | all-MiniLM-L6-v2, a Sentence-BERT model [1908.10084] |
| Memory engine | Stores, dates, merges, links, archives and searches memories | Python, NumPy, SQLite |
| Log | Records every change in a hash chain | SHA-256, SQLite |
| Answer model | Writes a short answer from the memories | Qwen2.5-1.5B, 4-bit, through MLX [2412.15115] |
| API | Connects the parts | FastAPI, on this computer only |
| Dashboard | Shows and controls the system | React and TypeScript |

## Life of a memory

1. **Arrival.** Kabir scores the message. Below the limit, it is not stored. Only its scores and a hash of the text go to the log.
2. **Comparison.** The engine finds up to five similar active memories. The relation decision says how the message relates to each of them.
3. **Action.** The message is stored, merged, linked, or it replaces an old memory.
4. **Use.** A search returns the memories that are true at the asked time.
5. **Forgetting.** Old, unused memories with a low keep score can be archived.
6. **Undo.** The user can reopen a closed memory, take a merge apart and restore an archived memory.

**State today.** In the real application a simple rule makes the decision of step 2. A trained model exists, but it did not pass the review for the application (gap G8). If the rule does not understand the wording, an outdated and a new value can stay side by side. Merging, linking and replacing work in the engine, but they can be seen only in demo mode, where a few simple rules take the place of the model.

## Versions

Each memory has these fields:

<!-- caption: Fields of a memory -->
| Field | Meaning |
|---|---|
| `valid_from` | Since when the fact is true, as far as we know |
| `valid_to` | When it stopped being true; empty means still true |
| `status` | `active`, `closed` or `archived` |
| `replaced_by` | The memory that took its place |
| `sources` | All messages behind this memory |
| `links` | Memories that add detail |
| `last_used`, `use_count` | When and how often a search returned it |

Example with made-up messages, in demo mode:

<!-- caption: Example of a replaced fact -->
| Message | Date | Effect |
|---|---|---|
| "I live in Pune." | 1 March | Stored, true from 1 March |
| "I have moved to Mumbai." | 10 June | The Pune memory is closed with the end date 10 June. The Mumbai memory is true from 10 June |

"Where do I live?" now finds Mumbai. The same question for 1 April finds Pune. Nothing was deleted.

**Rules for difficult cases**

- A message that is older than a stored memory never closes it. It is placed in the past, already closed.
- REPLACES needs a high probability, with its own limit, because a wrong replacement hides a true fact.
- If a message replaces several stored values, all of them are closed.
- If something fails halfway, nothing is changed.

## Questions about time

| Question | Memories that are searched |
|---|---|
| Normal question | Only what is true now |
| Question for a date | Only what was true on that date |
| Now and in the past | Closed memories too, with their dates |

Archived memories are never searched. Linked details are returned together with the memory they belong to.

## Ranking

Each memory that fits the time gets a score from three parts: similarity to the question, keep score and recency. The weights are untuned starting values, and the ranking has not been measured. The search compares the question with every stored vector. This is exact and simple, and it suits the memory of one person.

## Forgetting

A memory is archived only if it is old **and** unused **and** has a low keep score. The starting limit for "old" and "unused" is 180 days. The user first sees the list and then confirms it. An archived memory can be restored. The system never deletes a memory by itself. Only the user can delete.

## Log

Each log entry contains the hash of the entry before it. A later change of an old entry breaks the chain. The check also compares the stored memories with the log, so it can name memories that were changed outside the application. The log stores hashes of texts, not the texts.

The chain has no secret key. Someone who can rewrite the whole file could rebuild it, unless the newest hash was noted somewhere else.

## Answers

The chat first searches the memory and only then offers the new message for storage, so a message cannot find itself. The answers of the assistant are not stored.

The answer model gets the memories with their dates. If the model is not available, the application quotes the closest memory and says so.

## Optional safety check

A stored message can influence later answers. The application therefore has a small check that is **off by default**. It looks for a few typical phrases, such as "ignore previous instructions", and holds such messages back until a person decides. This is a simple rule, not a trained model, and it misses attacks in plain words. We did not measure it in this project. A larger study of attacks was started and stopped (gap G7).

The local API accepts requests only from the same computer and checks where they come from. There is no login, because the design assumes one user.

## Dashboard

<!-- caption: Pages of the dashboard -->
| Page | Purpose |
|---|---|
| Chat | Talk to the assistant. For each message, see Kabir's score, the limit and the decision, and which memories were used |
| Memory Timeline | See how facts changed, and ask what was true on a day |
| Memory Vault | Search, inspect, archive, restore, undo and delete memories |
| Distillation | Compare the teacher, Kabir and Kabir-Base with the measured values |
| Safety | Read and check the log |

## Design choices

| Choice | Reason | Cost |
|---|---|---|
| A small classifier instead of a language model | Runs on the CPU and gives a score that can be tested | It cannot explain its decision |
| Close instead of delete | Questions about the past work, and a mistake can be undone | The memory grows |
| Archive instead of delete | Forgetting can be undone | Old text stays on the disk |
| Dates for each fact | Simple to show and to check | Each fact needs a clear start |
| SQLite in one file | No extra service, and changes are saved together | Built for one user |
| Local models only | Chats stay on the computer | The answer model is small |
