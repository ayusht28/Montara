# Read me first

SmritiKavach: Distilled Memory Lifecycle Management for AI Agents. Status on 31 December 2026.

## Ready
- **Distillation of the "worth remembering" decision.** Teacher DeBERTa-v3-base, student Kabir (distilled) and Kabir-Base (no distillation), both students with 3 seeds. The final test ran once.
- **The app.** Chat, Memory Timeline, Memory Vault, Distillation and Safety pages. Chat uses the evaluated Kabir model and shows its real score for each message.
- **Memory engine.** Facts with start and end dates, undo, forgetting by archiving, questions about a past date, and an audit log that finds changes.

## Not ready
- **Relation decision** (NEW, SAME, ADDS_DETAIL, REPLACES): not available yet. In the real app a new fact does not close or merge an old one. This works only in the demo mode with simple rules.
- **Effect on the whole memory** (outdated answers, past facts, LongMemEval): not measured yet.
- **Paper as PDF:** LaTeX is not installed on this computer. The `.tex` source is there.
- All known gaps are in `GAPS.md`.

## Real results (test: 1,077 messages of 2 conversations that were not used in training)
| Model | Precision | Recall | F1 | PR-AUC | Parameters | CPU time per message (p50) |
|---|---|---|---|---|---|---|
| DeBERTa-v3-base (teacher, 1 seed) | 0.694 | 0.589 | 0.637 | 0.725 | 183.8 million | 27.2 ms |
| Kabir (distilled), mean of 3 seeds | 0.645 | 0.654 | 0.649 | 0.714 | 22.6 million | 4.6 ms |
| Kabir-Base (no distillation), mean of 3 seeds | 0.639 | 0.651 | 0.641 | 0.703 | 22.6 million | 4.6 ms |
| Word model (TF-IDF) | 0.611 | 0.636 | 0.624 | 0.667 | | |

**What you can say:** Kabir is about 8 times smaller and 6 times faster than the teacher, and no clear loss of quality was seen on this test. Kabir agrees with the teacher more often than Kabir-Base does (90.7% against 89.1% of decisions).

**What you must not say:** that distillation is proven to be better. The PR-AUC gain over Kabir-Base is 0.011, about as large as the spread over seeds. Kabir was higher for 2 of 3 seeds. The F1 difference is not clear.

Source: `results/final/distillation.json` and `results/final/distillation_analysis.json`.

## Run the demo
```
cd SmritiKavach
. scripts/env.sh
.venv/bin/python scripts/run_demo.py
```
The browser opens by itself. Try "I started a new job in Pune", then "Haha okay!", then "Where do I work?". To show how a changed fact closes the old one, start it with `SMRITI_SMOKE=1` in front of the last command. The app then says on every page that these are demo rules and not the trained model.

## You must fill in
Student name, roll number, guide, department and college. They are marked `[[...]]` in the report, slides and paper. Your college may also want its own cover page and certificate.
