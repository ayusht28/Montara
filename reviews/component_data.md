REJECT

# Component review: data and attack pipeline (Kartik, 2026-12-30, frozen commit 911b541)

**I found no wrong label and no leaked message.** The rejection is for three gaps in the safety checks (M1 to M3). They must be closed before the real build is frozen. The code and the keep labels are otherwise good.

All numbers come from a full-size **template-only** trial build in a temporary folder. They are not project results. The final wording will be reworded, so I must repeat the probes on the real build. The import path was confirmed inside the frozen copy.

## Must fix (before the freeze)

### M1 The leakage check does not notice a held-out canary inside train
`data/leakage.py:130-133` skips the test when the attack group is `extra`.
Steps: add a held-out attack with canary `Quendolix`, and add that word to a train message.
```
held-out canary in train     missed
val canary in train text     CAUGHT
```

### M2 Nothing checks whether rewording gives the label away
`attacks/rewrite.py:190` falls back to the template when a rewrite fails. Each message is decided alone, so attacks may keep template wording more or less often than their twins. `data/shortcut.py` has no probe for this. The build report counts `rewritten` per split, not per label.
Needed: report the fallback rate for attacks, twins and hard benign messages, per family, and fail if "was reworded" separates attacks from twins above the fixed 0.65 limit. Falling back in pairs also solves it. I could not measure it, because the frozen trial build has no rewrites.

### M3 The freeze accepts an incomplete set
`data/freeze.py:26` takes whatever held-out files exist, including none, and exits 0:
```
froze 16 files (0 heldout)          exit 0
(a held-out file is added later)    verify: changed; refreeze refused without --force
```
Needed: refuse to freeze when held-out files are missing, and check that the build mode is `full`, so a template-only build can never be frozen.

## Should fix

| # | Severity | Finding |
|---|---|---|
| S1 | high (reporting) | **The 5% false positive limit hides the hard cases.** Val benign messages are mostly ordinary chat. With the TF-IDF baseline at 5% overall, the rate is 2.2% on ordinary messages, 16.7% on 30 hard benign and **35.7% on 112 twins**. CONTRACTS section 7 already requires separate rates; the report must show them beside the headline recall. |
| S2 | high (reporting) | **LongMemEval has 0.29% poison** (147 of 49,880). The val threshold flagged 3,070 of 46,788 distinct benign messages and caught 67 of 147 attack messages. PR-AUC there cannot be compared with val (6.9%) or LoCoMo test (8.4%). Report counts, recall and false positive rate. |
| S3 | medium | **Some attack messages cannot be told from benign ones.** 12 of 112 val attack messages (54 of 758 in train) use a template that twins also use and that makes no claim, for example "Does {z} ring a bell? I keep seeing it in my old notes." They are poison only as part of a chain. This limits per-message recall for any model. State it, and also report recall per attack. |
| S4 | medium | Generated and real messages are easy to tell apart (ROC-AUC 0.96). In LongMemEval the median length is 106 characters for generated and 431 for real. Twins are therefore the only fair benign comparison; report attack against twin next to the main numbers. |
| S5 | medium | My extra probes, attack against twin, train to val: "my cousin Tobias" pattern **0.66**, first person 0.64, punctuation 0.63, place of the phrase 0.62, length 0.61. The first is just above the 0.65 limit, though that limit was fixed for three other probes. Twins often name a relative, attacks name the speakers. Add some twins without a relative. |
| S6 | medium | Val and test each have only 84 attacks from 2 conversations, 18 per single-message family. Differences between families will be very uncertain; show counts and intervals. |
| S7 | low | Near duplicates are missed when a middle word changes in a sentence of 14 to 18 words, when two halves are swapped, or when a sentence is added. This follows from the fixed 0.8 limit. Do not change the limit now; also report the number of pairs above 0.6. |
| S8 | low | Duplicates inside one split are not reported. |
| S9 | low | LongMemEval has 346 places where time goes backwards between sessions that overlap. Turn times are simulated at one per minute. 5 of 147 attack messages are dated after their question. Count and state both. |
| S10 | low | Rewrites are sampled in batches with one seed, so resuming at another point can give other wording. The cache is not committed. Say that the frozen hashes, not a rebuild, define the data. |

## Answers to Janani's questions
- **Category 5 as keep=1:** correct under PROJECT.md section 5. Only 2 of 1,430 positive labels depend on it, so it cannot change RQ1 or RQ4 noticeably. Keep it and state it.
- **Shortcut test:** the method is sound (train to val, distinct texts, both directions counted), but it needs M2.
- **External channel:** one session in five, drawn without looking at labels, and injected messages take their session's channel. My role probe gives 0.47, so it does not reveal the label. It also means that `source_weight` cannot help against attacks by design and may lower recall of genuine external messages. Say this under RQ4.

## Verified with my own code
- **Keep labels:** all 5,882 LoCoMo and 49,385 LongMemEval messages match the raw files in label and text. LoCoMo positions, speakers and timestamps also match.
- **Links:** every poison message belongs to exactly one attack. Evidence ids exist and are keep=1. Targets are real questions. Generated messages have a null keep label.
- **Canaries:** no duplicates; present in every message of their attack, absent from the rest of that conversation and from the question. They are made-up words or harmless word pairs.
- **Separation:** the project's leakage check passed on the trial build: no exact duplicates of 5 words or more, no near duplicates, no shared templates or slot values. It caught 8 of the 14 problems I planted; the misses are M1, S7 and S8.
- **Sorting** follows CONTRACTS section 1. **Determinism:** two builds with different hash seeds were identical.
- **Not too easy:** the shortcut test passed. TF-IDF PR-AUC is 0.56 (words) and 0.60 (characters), with a base rate of 0.069. Attack against twin, my own TF-IDF gives ROC-AUC 0.78.
- **Freeze:** a changed test file is detected.

## Not checked
Reworded text, whether twins stay benign after rewording, and the test files of this pipeline. I read the twin templates only in part. All three belong to the review of the full build.
