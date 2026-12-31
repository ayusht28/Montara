# How SmritiKavach differs from MemWeight

MemWeight is an older project by the same student. It is kept beside this project for reading only. No code, data or result of MemWeight is used here, and its folder is not part of this repository. This page is based on reading its documents and code on 31 December 2026; nothing in it was run.

## In short

- **MemWeight asks:** which few stored facts should be sent with a question, within a token limit? It ranks facts with a weighted score and deletes unimportant ones.
- **SmritiKavach asks:** can small distilled models make the decisions of a memory (what to keep, and how a new message relates to an old one) nearly as well as a larger teacher, on a laptop CPU?

MemWeight's own report names our starting point. Its automatic correction check replaced 3 of 40 outdated facts on its unseen test, and it says that telling corrections apart "needs real understanding, which word rules and small vectors do not have".

## Feature by feature

| Feature | MemWeight | SmritiKavach | Role here |
|---|---|---|---|
| Trained model | Two logistic regressions on fixed MiniLM vectors | DeBERTa-v3-base teacher and a fine-tuned MiniLM student | **Main** |
| Knowledge distillation | None | Teacher to student, against the same student without distillation, 3 seeds | **Main** |
| Is a message worth keeping? | Word rules and an importance estimate | Learned decision, a model of its own (Kabir) | **Main** |
| How a new message relates to an old memory | Yes or no: does it replace the closest fact? | Four classes: NEW, SAME, ADDS_DETAIL, REPLACES, a second small model | **Main**, but the REPLACES case overlaps |
| Replaced facts | Marked inactive, never sent, deleted after 90 days | Closed with an end date, never deleted by the system | **Main** |
| "What was true before?" | Not supported | Questions about now, about the past, and about a given date | **Main** |
| Merging repeated facts | The same sentence replaces its older copy | SAME memories are merged and all source messages are kept | **Main** |
| Linking details | None | ADDS_DETAIL memories are linked and found together | **Main** |
| Forgetting | Deletes or shortens old, unimportant, unused facts | Archives them; the user can restore them | Supporting: the idea is already in MemWeight |
| Ranking | Weighted sum: relevance, recency, importance, use | Similarity over the memories that are valid at the asked time, with optional weights | Supporting: weighted ranking is already in MemWeight |
| Attack check | Rules and a logistic regression, with quarantine | One small optional safety page and one report section | Supporting |
| Correcting by hand | "Correct" button and suggestions | The user can reopen, restore and delete | Supporting |
| Personal data masking | Yes | No | Not included |
| Test data | Made-up chats and pairs | LoCoMo, our own relation pairs, and LongMemEval as an outside test | **Main** |
| Audit log | None | Hash-chained log of every change | Supporting |

## What this means for our claims

- "Detects that a fact was replaced" and "forgets old facts" are not new parts of this project.
- The new parts, compared with MemWeight, are distillation, the four-way relation decision, dated versions with questions about the past, merging that keeps its sources, and the evaluation of these parts.
- "New compared with MemWeight" does not mean new in research. Published work already has several of these parts; see `RELATED_WORK.md`.

## How copying is prevented

- Only Janani read MemWeight in order to plan. The agents who write code and data are told not to open it.
- Kartik compares both projects for copied code, data and wording, and records the result in `reviews/`.
- `.gitignore`, the commit tool, ruff and the tests exclude the folder.
