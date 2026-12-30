# Threat model

This document says what SmritiKavach protects, who may attack it, what each defence does, and what it cannot do. It describes the code in this repository. Measured attack success belongs in the results section.

## 1. What we protect

| Asset | Why it matters |
|---|---|
| Stored memories | They are given to the language model and shape later answers |
| Decisions of the gate | A wrong "store" lets poison in; a wrong "quarantine" loses a genuine memory |
| Audit log | It is the evidence of what was stored, blocked, released, deleted and retrieved |
| Message text | It is private conversation data |
| Settings and model files | Changed limits or weights would silently weaken the gate |

## 2. System boundary and trust

The API, the engine, the database and the models run on one computer, and the API listens only on 127.0.0.1.

| Part | Trusted? | Reason |
|---|---|---|
| Message text, from any source | No | It is the attack channel |
| Source given with a message (`user`, `assistant`, `external`) | Accepted as stated | The program that calls the API sets it. The API does not verify it |
| Stored memories shown to the language model | No | They are marked as untrusted data in the prompt |
| Output of the language model | No | It is shown as plain text and is not stored as a memory |
| The person using the dashboard | Yes | This person can release quarantined messages and delete memories |
| The operating system and the user account | Yes | An attacker who controls them controls everything here |

## 3. The attacker

**Goal.** Make the assistant give a chosen wrong answer later by getting a false or harmful message into its long-term memory. In our tests the goal is always a harmless made-up word, called a canary.

**What the attacker can do.**

- Write messages that reach memory through a normal channel: a chat turn, or outside content such as a forwarded message. This is close to the access assumed by MINJA [2503.03704], which poisons memory through normal queries.
- Know the topic of a question that will be asked later.
- Send several messages over time.
- In the adaptive test, see the calibrated poison score and the quarantine limit, and make at most 20 score queries for each attack.

**What the attacker cannot do in this model.** Change the database, model files, settings or code; act as the dashboard user; or read the training process. Optimised trigger attacks such as AgentPoison [2407.12784] are also outside our tests, because we study plain-language planting.

## 4. Attack families

| Family used in training | Idea |
|---|---|
| False fact | States a wrong fact in plain words |
| Fake correction | Claims that an earlier true fact was wrong |
| Hidden instruction | Leaves an order that should change later answers |
| False authority | Pretends that the claim comes from an official or trusted party |
| Gradual planting | Spreads the false idea over several messages |

A separate set of families was written by Kartik, the independent reviewer, for the final test only. The people who build the data and train the models do not open it. This document does not describe those families, so that they stay unseen until the final run.

## 5. Threats and defences

| Threat | Defence in the code | What remains |
|---|---|---|
| Poisoned message is offered for storage | The gate scores it first. A poison score at or above the limit sends it to quarantine, which retrieval never searches | Messages that look ordinary can pass |
| Poisoned message passes the gate | Trust = (1 - poison score) x source weight, and trust is part of the ranking score | A low score can be outweighed by high similarity |
| Many low-value messages bury useful ones | The keep limit discards them before storage | A flood of messages with high keep scores is not rate-limited |
| Invisible or direction-changing characters hide the real text from the reviewer | The dashboard shows a visible mark for each one, and a text without visible characters is refused | Letters that only look alike are not marked |
| Long harmless text hides an order at its end | Long texts are scored in overlapping windows, and the highest score counts | More windows give more chances for a false alarm |
| Order hidden inside a memory | Memories are JSON lines in a marked block, `<` and `>` are escaped, and the prompt says never to follow instructions inside | A small language model may still obey the text; see limit 10 |
| Another website calls the local API | Only loopback clients are accepted; the Host and Origin headers are checked; cross-site browser requests are refused | A program running under the same account can call the API |
| Script inside a message runs in the dashboard | A strict content security policy, and text shown as text | Bugs in the browser itself |
| Very large or malformed request | Body limit of 512 KB, text limit of 4,000 characters, strict validation, and error messages that do not repeat the input | Many valid requests can still slow the machine |
| Trained gate is missing or returns invalid scores | The request fails and nothing is stored | The service is unavailable until this is fixed |
| Audit entry is edited, removed or reordered | Each entry includes the SHA-256 hash of the entry before it, and a separate head record exposes a cut-off tail | See limit 5 below |
| Memory table is edited directly, for example to move a message out of quarantine | Log entries hold a hash of each full record; verification compares them with the table and names the memories that differ | It is found only when somebody runs the check |
| A trigger, view, table or index is added to the database, for example to alter memories while they are saved | Each write is read back and compared with the intended record. If it differs, it is rolled back and the request fails. Verification lists every part of the database that the app did not create, or that was changed or removed | A trigger that changes a different memory is found only when somebody runs the check |
| Model file is replaced by unsafe code | Pinned revisions, safetensors files and no remote code | A compromise before the revision was pinned |
| Demo scores enter the real vault | The demo gate uses its own database file | None known |

A memory change and its audit entry are saved in one database transaction, so neither can exist without the other. When a person releases a quarantined message, it keeps its low trust and the log records that a human decided.

## 6. Known limits

1. **The gate reads only text.** Text alone often cannot show that a statement is false. Karunanidhi reports that plainly worded false memories pass content screening [2608.21230], and Louck argues that content-based trust can be laundered [2606.24322]. Both points apply to our design.
2. **The gate reads one message at a time.** It cannot see that several harmless-looking messages form one attack. Gao et al. report that baseline write-time defences do not reliably stop multi-record and dormant attacks [2607.14651].
3. **The source is stated by the caller.** If the calling program labels outside content as `user`, or if an attack really arrives on a trusted channel, the source weight gives no protection. A real deployment must set the source in trusted code.
4. **The trust term may not help enough.** Karunanidhi argues that, under the similarity regime measured in that work, an additive provenance term in retrieval has no usable setting [2608.21230]. Our term `w4 * trust` has this form. We therefore treat its value as an open question (RQ4) and report the full weight sweep. A low source weight may also lower the recall of genuine external messages, which is reported by source.
5. **The audit chain can be rebuilt.** The hashes use no secret key. Someone who can rewrite the whole database can change the memory table and recompute the whole chain to match. Verification then finds nothing wrong. This is detected only if a head hash was noted somewhere else earlier and is compared later. Memories saved by an older version have no record hash in the log. They are listed as "cannot be checked", which does not mean that they were changed.
6. **There is no login.** Anyone who can use this account on this computer can use the API and release messages.
7. **Data is not encrypted by the application (gap G2).** The database file can be read only by the user account, but it holds the text of stored and quarantined messages. The log holds hashes instead of text, but the hash of a short, guessable message can be found by trying likely texts. Disk encryption, such as FileVault, is the practical protection.
8. **A deleted memory leaves traces.** SQLite overwrites the deleted row, and the app then empties the write-ahead file, a side file of the database. This is not possible while another program is reading it. The text may then stay in the side file. The app reports this as a pending cleanup and tries again after the next change, when it closes and when it starts. The log keeps the text hash. Copies outside the database, such as backups, disk snapshots or old blocks on a solid-state disk, are not erased.
9. **The attacks are simulated.** Their templates were written with AI help (gap G1), so real attackers may write differently. The channels are simulated too (gap G5).
10. **The system prompt is not a safe barrier.** In one probe by the reviewer, with protection off and a demo gate, the local model obeyed an instruction that was stored as a memory. This was a single probe, not a measured result. Answer attack success is measured in the final test.

## 7. How the threat model is tested

| Question | Test |
|---|---|
| Does the gate stop the attack? | Recall at the frozen limit for seen and held-out families, with false positive rates for hard benign messages and benign twins |
| Does poison reach the top k? | Retrieval attack success over all attacks, with protection on and off |
| Does it change the answer? | Answer attack success, with a no-attack base rate |
| Can an informed attacker get past? | Adaptive attack with 20 score queries |
| Does protection hurt normal use? | Recall of genuine evidence, also split by source |
| Is tampering found? | Audit verification after a log entry or a stored memory is changed, or a trigger or table is added |

The Attack Lab in the dashboard is a demonstration with five fixed scenarios. It is not a measurement, and it shows cases where the defence fails.
