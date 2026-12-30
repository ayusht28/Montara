# Literature review

The descriptions below are based on the abstracts of the papers, not on a full reading. Results from other papers are not quoted as numbers, because their test setups differ from ours.

## Long-term memory and its benchmarks

LoCoMo provides very long dialogues with questions about them [2402.17753]. We use it for training and in-domain testing. LongMemEval provides 500 questions on long chat histories [2410.10813]. We use a sample of it to test on data that differs from the training data.

Two recent papers work on memory quality. LightMem uses small language models to run memory operations [2604.07798]. It targets efficiency, not poisoning. DeferMem distils evidence at question time with reinforcement learning [2605.22411]. "Distillation" there means condensing text, not training a student from a teacher.

## Models and distillation

Hinton et al. train a small model to match the softened outputs of a larger one [1503.02531]. We use this loss with two outputs. Our teacher is DeBERTaV3 [2111.09543] and our student is a small MiniLM encoder [2002.10957]. Sentence-BERT [1908.10084] is the basis of our retrieval embeddings, and a Qwen2.5 model [2412.15115] writes answers locally.

## Attacks on agent memory

AgentPoison places backdoor triggers in the memory or knowledge base of an agent [2407.12784]. MINJA needs only normal queries to poison memory [2503.03704]. We assume access similar to MINJA, but our attacks use plain language and harmless goals.

Dash et al. give a study and taxonomy of memory poisoning [2606.04329], which we used to choose attack families. MemPoison is a benchmark in which baseline write-time defences do not reliably stop multi-record and dormant attacks [2607.14651]. This is why we include a gradual family with several messages. Lin et al. survey attacks, defences and governance over the whole memory lifecycle [2604.16548].

## Defences before storage and at retrieval

This is the area closest to our work.

- **MemSentry** decides to accept, review or quarantine before a write. It uses source trust and a replaceable text classifier, and it already compares regular expressions, TF-IDF with an SVM, sentence embeddings with logistic regression, and SetFit [2609.08747]. It is very close to our gate. We differ in teacher-student distillation, the added keep score and the use of conversation data.
- **Devarangadi Sunil et al.** combine trust scoring with trust-aware retrieval and decay over time [2601.05504]. We learn the score with a small distilled model and also score usefulness.
- **AM-Sentry**, presented with the GhostWriter attack, uses a saving policy and a screen at retrieval [2607.06595]. Its structure is close to ours. We add a learned, distilled score.
- **MEMSAD** detects anomalies in meaning with a calibrated score [2605.03482]. We use supervised distillation and add a keep score.
- **MIND** is a lightweight detector for behaviour over several turns [2607.28103]. We check single messages and learn from a teacher.
- **Accept Changes, Reject Attacks** fine-tunes a memory manager to accept real changes and reject attacks [2610.41056]. It faces the same tension as our hard benign corrections, but it trains the language model itself.
- **CAPTURE** separates real preference change from poisoning by tracking beliefs over time [2609.02265]. It uses history, while our gate sees one message.

## Defences after harm

MemAudit finds which stored memories caused harm [2605.23723]. MemSurgeon traces and repairs groups of poisoned entries after an alarm [2612.13381]. Our gate acts before storage and does not repair memory, so these methods could be used together with it.

## Criticism that applies to our design

Three papers question ideas that we use.

**Utility Under Attack** shows that plainly worded false memories pass content screening. It also argues that, under its measured similarity regime, an additive provenance term in retrieval has no usable setting [2608.21230]. Our ranking score contains exactly this kind of term, `w4 * trust`. We do not assume that the criticism is wrong or that our data avoids it. Instead we:

- report the full sweep of the trust weight on validation data, not only the chosen value;
- report recall of genuine evidence by source on test data, so that harm to genuine external messages is visible;
- report plain false facts as a separate row;
- accept "the trust term does not help" as a possible answer to RQ4.

**Louck** argues that trust based on content can be laundered, and binds authority to the origin of a message [2606.24322]. This applies to every defence that relies on content, including ours. We use a source weight, but our system does not prove the source.

**Singh** warns that reliability taken from content can be manipulated, and limits trust by provenance [2606.22030]. We multiply the content score by a source weight, so trust can never be higher than that weight.

**The Price of Safety** measures the benign cost of memory defences on LoCoMo [2609.22818]. It is a reason to report genuine recall beside attack success.

## The gap we study

| Idea | Already in earlier work? |
|---|---|
| Filtering before a write | Yes, for example [2609.08747] |
| Learned text classifiers before a write | Yes [2609.08747] |
| Quarantine | Yes [2609.08747] |
| Trust-aware retrieval | Yes [2601.05504] |
| Lightweight detection | Yes [2607.28103] |
| One small distilled encoder with keep and poison scores before storage, measured on an ordinary CPU with a same-budget labels-only control | Not found in our limited search |

To the best of our knowledge, and based only on this limited search, the last row has not been studied. We claim nothing wider.

**Limits of the search.** The search used three web searches, direct arXiv lookups and one separate arXiv query for memory poisoning by the reviewer (81 records, not all read) on 2026-12-30. Unpublished, non-arXiv and very recent work may be missing.
