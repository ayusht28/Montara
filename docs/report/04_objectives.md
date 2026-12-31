# Objectives

1. **Prepare labelled data** for the decision "worth remembering" from LoCoMo, split by conversation.
2. **Train a teacher** and continue only if it clearly beats a simple word model on validation data.
3. **Distil the teacher into Kabir**, a small model for the CPU.
4. **Train Kabir-Base**, the fair comparison without a teacher.
5. **Prove that the distillation is real**, with checks of the soft scores, the loss and the frozen teacher.
6. **Measure** precision, recall, F1, PR-AUC, size, CPU speed and agreement with the teacher, on test data that is used once.
7. **Build a versioned memory** with end dates, merging, linking, questions about the past, an archive, undo and a log.
8. **Build a local application** that uses the trained Kabir and shows its score for each message.
9. **Prepare the relation decision:** define the four relations, and build and check a first data set.
10. **Report honestly**, with every measured number taken from a result file by a script.

<!-- caption: Research questions and objectives -->
| Research question | Objectives | State |
|---|---|---|
| RQ1: teacher against student | 1, 2, 3, 6 | Studied in this report |
| RQ2: distillation against labels only | 3, 4, 5, 6 | Studied in this report |
| RQ3: relation decision | 7, 9 | Measured on generated data |
| RQ4: effect of each memory part | 7 | Measured on generated data |
