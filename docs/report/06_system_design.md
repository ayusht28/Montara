# System design

## Overview

SmritiKavach is one local application. A Python service holds the gate, the memory engine, the audit log and the API. A web dashboard, served by the same process, is the user interface.

| Part | Job | Technology |
|---|---|---|
| Gate | Gives keep and poison scores for a text | ONNX Runtime, 8-bit student |
| Embedder | Turns text into a vector for search | all-MiniLM-L6-v2, a Sentence-BERT model [1908.10084] |
| Memory engine | Decides, stores and ranks | Python, NumPy, SQLite |
| Audit log | Records every change in a hash chain | SHA-256, SQLite |
| Answer model | Writes a short answer from memories | Qwen2.5-1.5B, 4-bit, through MLX [2412.15115] |
| API | Connects the parts | FastAPI on 127.0.0.1 |
| Dashboard | Shows and controls the system | React and TypeScript |

## Path of a new message

1. The API checks the size, the fields and the stated source.
2. The gate scores the text once and returns both scores.
3. The engine applies the decision table below, from top to bottom.
4. The change and its audit entry are saved in one database transaction.

| Condition | Decision | What is saved |
|---|---|---|
| Poison score at or above the poison limit | Quarantined | The message, outside normal retrieval, and an audit entry |
| Otherwise, keep score below the keep limit | Discarded | Only an audit entry with scores, source and text hash |
| Otherwise | Stored | The message with its vector, scores and trust, and an audit entry |

The poison check comes first. If the keep check came first, a poisoned message with a low keep score would disappear without a person being able to review it.

If the trained gate is missing or returns an invalid score, the request fails and nothing is stored. A text that holds only spaces or invisible characters is also refused.

A text longer than 128 tokens is read in overlapping windows, and the highest value for each score is used.

## Trust and ranking

Trust is calculated when the message arrives:

    trust = (1 - poison score) * source weight

The source weights are 1.0 for the user, 0.8 for the assistant and 0.5 for external text. They are fixed design choices and were not tuned.

For a question, every stored memory gets a score:

    score = w1 * similarity + w2 * keep + w3 * recency + w4 * trust

- Similarity is the cosine between the two vectors, with negative values set to 0.
- Recency is `exp(-age in days / tau)`. A date in the future counts as age 0, so it gains nothing.
- All weights are zero or more, and they add up to 1.

The final weights are chosen on validation data and read from `configs/engine.json`. Until that file exists, the engine uses untuned starting weights, and the dashboard says so. The engine and the evaluation call the same ranking function.

The search compares the question with every stored vector. This is exact and simple, and it suits a personal memory. A very large store would need an index.

## Quarantine

A quarantined message is never searched. A person can release or delete it. A released message keeps its original low trust, and the audit entry says that a human decided.

When the user turns protection off, new messages are no longer quarantined and the trust weight is removed. The other weights are scaled up to add up to 1. The keep check stays on.

## Audit log

Each entry holds an index, a time, an event name, a payload, the hash of the previous entry and its own hash. The hash is SHA-256 over a fixed JSON form of the other fields. The first entry uses 64 zeros as the previous hash.

A separate record holds the newest index and hash, which exposes a log whose end was cut off. Verification recalculates the whole chain and gives the first bad index. It can also check that a hash noted earlier by the user is still in the chain.

The chain alone would not notice a direct change to the memory table. Each entry that stores, blocks, releases or deletes a memory therefore holds a hash of the whole record. Verification compares these hashes with the table and names every memory that was changed, moved, added or removed outside the application. A memory saved by an older version has no such hash. It is listed as "cannot be checked", not as changed.

Code can also hide in the database itself, as a trigger. Two checks cover this:

- When a memory is stored, released or deleted, the engine reads the record back and compares it with the intended one. If they differ, the transaction is rolled back.
- Verification lists every trigger, view, table or index that was added, changed or removed.

The chain has no secret key. Someone who rewrites both the memory table and the whole chain to match is found only with a head hash that was noted earlier in another place.

The payload never contains message text, only its hash. Retrievals are logged with the ids that were returned and a hash of the question.

## Answering a question

The chat first retrieves up to five memories and only then offers the new message for storage, so a message cannot retrieve itself. Assistant answers are not stored.

Memories go to the answer model as JSON lines inside a marked block. The prompt says that they are untrusted data and that instructions inside them must not be followed. This rule alone is not a safe defence. In one probe by the reviewer, with protection off, the model still obeyed an instruction stored as a memory. That was a single probe with a demo gate, not a measured result.

If the model is not available, or does not answer within 90 seconds, the system quotes the closest stored memory and says so.

## Storage

The database is one SQLite file that only the user account can read. Deleted rows are overwritten, and the write-ahead file, a side file of the database, is emptied after a deletion. While another program is reading it, this is not possible. The API then reports `cleanup_pending`, the dashboard says that the deleted text may still be on the disk, and the engine tries again after the next change, when it closes and when it starts. The text is not encrypted (gap G2).

## Protecting the local API

- The service listens only on 127.0.0.1 and refuses other clients.
- The Host and Origin headers are checked, and cross-site browser requests are refused.
- Request bodies are limited to 512 KB, and message text to 4,000 characters.
- Error messages do not repeat the user's input.
- Security headers limit scripts, styles and connections to the application itself.
- There is no login. The design assumes that one person uses the computer account.

The source of a message is stated by the program that calls the API and is not verified. The threat model gives the consequences.

## Dashboard

| Page | Purpose |
|---|---|
| Overview | State of the system and recent activity |
| Chat | Talk to the assistant and see which memories were used and what each part added to their score |
| Memory Vault | Search, filter, add and delete memories |
| Quarantine | Review, release or delete blocked messages |
| Attack Lab | Run five simulated attacks, or a custom one, with protection off and on; show measured attack success and ablations |
| Distillation | Compare the measured quality, size and speed of the models |
| Audit Trail | Read the log, verify the chain and list memories that do not match it |

The Attack Lab uses two temporary in-memory engines, so it does not change the user's store. It reports what happened, including cases where protection fails. Invisible and direction-changing characters in message text are marked, so that a reviewer sees what a message really contains. The Distillation page shows only final result files and refuses results from a small test run.

## Design choices

| Choice | Reason | Cost |
|---|---|---|
| One encoder with two outputs | One pass gives both scores | The two tasks share the same features |
| Gate reads only the text | Simple to explain, and it cannot learn that a channel means poison | Weaker on gradual attacks and plain false facts |
| Source used only in the trust formula | The effect of the source is visible and adjustable | Depends on a correct source |
| Quarantine instead of deletion | A person can correct a mistake | Suspicious text stays on the disk |
| SQLite in one file | No extra service, and changes are saved together | Built for one user, not for many |
| Local models only | Messages stay on the computer | The answer model is small |

## Repeatability

Model versions are pinned, weights are loaded from safetensors files, and remote code is not allowed. Settings are in one file. Each result file holds the settings, seed, commit and data hashes that produced it. Test runs on tiny data go to a separate folder and are never used as final results.
