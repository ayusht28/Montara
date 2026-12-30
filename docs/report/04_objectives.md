# Objectives

1. **Build a labelled dataset.** Combine genuine conversations with simulated attacks, benign twins and hard benign messages. Take keep labels only from the evidence marks in the datasets, and poison labels only from how each message was made.
2. **Train a teacher** with two outputs, a keep score and a poison score.
3. **Distil the teacher into a small student**, and convert the student to an 8-bit model for the CPU.
4. **Train a fair control.** Train the same student on labels alone, with the same data, number of tuning trials and selection rule.
5. **Compare with simple baselines:** hand-written rules, and TF-IDF with logistic regression.
6. **Build a memory engine** with storage, quarantine, trust-weighted retrieval and a hash-chained audit log.
7. **Test security.** Measure attack success at retrieval and in answers, on seen and held-out attack families and against an adaptive attacker.
8. **Measure the cost of protection:** recall of genuine evidence, false positives, model size and latency.
9. **Provide a usable local system** with an API and a dashboard that shows results, including failures.
10. **Make the work repeatable** with pinned models, fixed seeds, frozen settings and result files produced by code.

| Research question | Objectives that answer it |
|---|---|
| RQ1: teacher against student | 2, 3, 8 |
| RQ2: distillation against labels only | 3, 4 |
| RQ3: unseen attack families | 1, 7 |
| RQ4: trust-weighted retrieval | 6, 7, 8 |
