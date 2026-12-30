# Dashboard and text: what would not survive an examiner (Tara, 2026-12-30)

Tara's own findings from screenshots with the demo gate and no results. The text list is not complete: only report sections 01, 03 and 04 were read in full. Remove an item only when it is fixed and checked.

## First: things that can mislead
- [ ] All pages: the sidebar says "Gate: Ready" while the demo gate runs. It should say "Demo gate"
- [ ] Charts and tables say "95% interval" and do not read the LoCoMo range (`range_over_conversations`, `ci_wording`)

## Text
- [ ] `docs/report/02_literature_review.md`: "has not been studied" claims too much; we only did not find it
- [ ] "Ordinary CPU" or "ordinary laptop" in the introduction, literature review, problem statement, paper and viva guide: name the Apple M5
- [ ] `01_introduction.md`: the cost of a large model has no number or source
- [ ] `03_problem_statement.md`: "People really do correct themselves" and "A strict filter would block these" have no source
- [ ] `04_objectives.md`: "usable" system, but there was no user study
- [ ] `01_introduction.md`: cut the structure paragraph and "This design has two problems."
- [ ] `08_implementation.md`: the test paragraph has no count and no finding
- [ ] The novelty statement appears 4 times, "one message at a time" in 9 files, the system-prompt probe in 5: say each once per document
- [ ] `docs/VIVA_GUIDE.md` explains the wording interval and the masked keep loss twice
- [ ] `05_methodology.md` has about 3,500 words and needs a cutting pass
- [ ] Read 05, 06, 08 and the viva guide in full

## Dashboard redesign: follow one message through the gate
- [ ] Overview: 14 "Not measured" cells, no main finding, no path of a message
- [ ] Attack Lab: show why a message was blocked, with its score against the limit, and what the ranking did
- [ ] Quarantine: show the reason and how far the message is over the limit
- [ ] Vault: show how trust was calculated
- [ ] Distillation: show the training and an example where teacher and student differ
- [ ] Chat: example questions at the start
- [ ] Audit: seconds in times, visible links between hashes, a calmer list of problems
