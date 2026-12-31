# Model card: Kabir

## What it is

**Kabir** decides whether a chat message is worth remembering. It gives a score from 0 to 1. The application keeps a message if the score reaches a limit.

**Kabir is a fine-tuned open model. It was not built from zero.** Its starting point is `nreimers/MiniLM-L6-H384-uncased`, a text encoder with 6 layers. We added one linear output and trained the whole model.

| Name | Starting point | Trained on |
|---|---|---|
| DeBERTa-v3-base (teacher) | `microsoft/deberta-v3-base` | Labels |
| **Kabir (distilled)** | `nreimers/MiniLM-L6-H384-uncased` | Soft scores of the teacher and labels |
| Kabir-Base (no distillation) | `nreimers/MiniLM-L6-H384-uncased` | Labels |

The display names are set in `configs/base.yaml`, under `names`.

## Training

| Setting | Value |
|---|---|
| Data | LoCoMo messages, see the [data card](DATA_CARD.md) |
| Loss of Kabir | `alpha x T^2 x KL(teacher, Kabir) + (1 - alpha) x label loss` |
| Temperature, alpha | T = 2, alpha = 0.5, fixed before training |
| Students | 6 epochs, 32 messages in one step, learning rate 0.00006, seeds 0, 1 and 2 |
| Teacher | 4 epochs, 16 messages in one step, learning rate 0.00002, seed 0 |
| Selection | Best epoch by PR-AUC on validation |
| Score | Platt scaling, fitted on validation |
| Limit | Best F1 on validation |

Kabir and Kabir-Base get the same messages in the same order, with the same seeds and settings. Only the teacher is different.

## Results on the test conversations

The test ran once, on two conversations. Values of the students are given Not measured yet [NM:runs], with the standard deviation after ±.

| Model | Precision | Recall | F1 | PR-AUC |
|---|---|---|---|---|
| DeBERTa-v3-base (teacher) | Not measured yet [NM:teacher-precision] | Not measured yet [NM:teacher-recall] | Not measured yet [NM:teacher-f1] | Not measured yet [NM:teacher-pr-auc] |
| Kabir (distilled) | Not measured yet [NM:kabir-precision] | Not measured yet [NM:kabir-recall] | Not measured yet [NM:kabir-f1] | Not measured yet [NM:kabir-pr-auc] |
| Kabir-Base (no distillation) | Not measured yet [NM:base-precision] | Not measured yet [NM:base-recall] | Not measured yet [NM:base-f1] | Not measured yet [NM:base-pr-auc] |
| Word model (TF-IDF) | Not measured yet [NM:words-precision] | Not measured yet [NM:words-recall] | Not measured yet [NM:words-f1] | Not measured yet [NM:words-pr-auc] |

- **Did distillation help?** Not measured yet [NM:rq2-short]
- **On validation.** Not measured yet [NM:on-validation]
- **Against the teacher.** Not measured yet [NM:rq1-short]
- **Against the simple model.** Not measured yet [NM:word-model]
- **Agreement.** Not measured yet [NM:agree]
- **Size and speed.** Not measured yet [NM:rq1-cost]

## The file in the application

Not measured yet [NM:app-seed]

`load_kabir()` compares the hash of the weights with the saved hash and stops if they differ. The model runs on the CPU with PyTorch, in 32-bit precision. An 8-bit version is not available yet.

## Use

**Meant for:** English chat messages in a personal assistant, for research and teaching.

**Not meant for:** commercial use, because of the licence of LoCoMo; decisions about health, money, law or people; other languages; finding harmful messages.

## Known limits

- It reads one message at a time. Short answers such as "Yes, on Friday" are hard to judge alone.
- The labels show what the questions of LoCoMo needed, not what a real person would want to keep.
- The test is small, and the teacher has only one seed (gap G10).
- It does not decide whether a message repeats or replaces an old fact. That model has not been trained (gap G8).

## Licence

The starting models have the MIT licence. LoCoMo has CC BY-NC 4.0. Check these terms before you share or use the trained weights. The weights are not in the repository.
