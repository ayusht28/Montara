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
| Temperature, alpha | T = 2, alpha = 0.5, not tuned, saved before any student was trained |
| Students | 6 epochs, 32 messages in one step, learning rate 0.00006, seeds 0, 1 and 2 |
| Teacher | 4 epochs, 16 messages in one step, learning rate 0.00002, seed 0 |
| Selection | Best epoch by PR-AUC on validation |
| Score | Platt scaling, fitted on validation |
| Limit | Best F1 on validation |

Kabir and Kabir-Base get the same messages in the same order, with the same seeds and settings. Only the teacher is different.

## Results on the test conversations

The test ran once, on two conversations. Values of the students are given <!--NM:runs-->as a mean over 3 seeds<!--/NM-->, with the standard deviation after ±.

| Model | Precision | Recall | F1 | PR-AUC |
|---|---|---|---|---|
| DeBERTa-v3-base (teacher) | <!--NM:teacher-precision-->0.694<!--/NM--> | <!--NM:teacher-recall-->0.589<!--/NM--> | <!--NM:teacher-f1-->0.637<!--/NM--> | <!--NM:teacher-pr-auc-->0.725<!--/NM--> |
| Kabir (distilled) | <!--NM:kabir-precision-->0.645 ± 0.013<!--/NM--> | <!--NM:kabir-recall-->0.654 ± 0.046<!--/NM--> | <!--NM:kabir-f1-->0.649 ± 0.020<!--/NM--> | <!--NM:kabir-pr-auc-->0.714 ± 0.011<!--/NM--> |
| Kabir-Base (no distillation) | <!--NM:base-precision-->0.639 ± 0.024<!--/NM--> | <!--NM:base-recall-->0.651 ± 0.093<!--/NM--> | <!--NM:base-f1-->0.641 ± 0.033<!--/NM--> | <!--NM:base-pr-auc-->0.703 ± 0.010<!--/NM--> |
| Word model (TF-IDF) | <!--NM:words-precision-->0.611<!--/NM--> | <!--NM:words-recall-->0.636<!--/NM--> | <!--NM:words-f1-->0.624<!--/NM--> | <!--NM:words-pr-auc-->0.667<!--/NM--> |

- **Did distillation help?** <!--NM:rq2-short-->Kabir reaches a test PR-AUC of 0.714 (standard deviation 0.011), Kabir-Base 0.703 (standard deviation 0.010). The gain is 0.011, about as large as the spread over the seeds, and Kabir is higher for 2 of 3 seeds. This is a small gain on this data, not a proven one.<!--/NM-->
- **On validation.** <!--NM:on-validation-->On the validation conversations, Kabir and Kabir-Base had almost the same PR-AUC: 0.625 and 0.625 (seed 0), 0.597 and 0.597 (seed 1), 0.637 and 0.640 (seed 2).<!--/NM-->
- **Against the teacher.** <!--NM:rq1-short-->Kabir reaches a test PR-AUC of 0.714 (standard deviation 0.011), the teacher 0.725. This difference is not clear on our test, which does not mean that the two are equal.<!--/NM-->
- **Against the simple model.** <!--NM:word-model-->The word model reaches a test PR-AUC of 0.667 and an F1 of 0.624. In PR-AUC, every run of the neural models is above it. In F1, 1 of 7 neural runs is not above it: Kabir-Base with seed 0.<!--/NM-->
- **Agreement.** <!--NM:agree-->Agreement with the teacher, Kabir against Kabir-Base: same decision 0.907 against 0.891, kappa 0.768 against 0.731, rank correlation 0.893 against 0.872. Kabir is closer to the teacher in all three. This is what distillation should do. It does not by itself make the decisions more correct.<!--/NM-->
- **Size and speed.** <!--NM:rq1-cost-->Kabir is 8.1 times smaller than the teacher and 5.9 times faster on the CPU of our laptop. Kabir has 22,565,761 parameters and a file of 90.3 MB. The teacher has 183,832,321 parameters and a file of 735.4 MB. One message takes 4.59 ms with Kabir and 27.21 ms with the teacher (median).<!--/NM-->

## The file in the application

<!--NM:app-seed-->The application uses seed 2 of Kabir. It had the best validation PR-AUC and was chosen before the test. On the test it reaches a PR-AUC of 0.705, the lowest of the Kabir seeds. We did not change the choice afterwards.<!--/NM-->

`load_kabir()` compares the hash of the weights with the saved hash and stops if they differ. The model runs on the CPU with PyTorch, in 32-bit precision. An 8-bit version is not available yet.

## Use

**Meant for:** English chat messages in a personal assistant, for research and teaching.

**Not meant for:** commercial use, because of the licence of LoCoMo; decisions about health, money, law or people; other languages; finding harmful messages.

## Known limits

- It reads one message at a time. Short answers such as "Yes, on Friday" are hard to judge alone.
- The labels show what the questions of LoCoMo needed, not what a real person would want to keep.
- The test is small, and the teacher has only one seed (gap G10).
- It does not decide whether a message repeats or replaces an old fact. A second Kabir model for that was trained on generated pairs, but the application does not use it (gap G8).

## Licence

The starting models have the MIT licence. LoCoMo has CC BY-NC 4.0. Check these terms before you share or use the trained weights. The weights are not in the repository.
