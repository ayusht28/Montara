# Methodology

## Overview

The work on the trained model has six steps:

1. Build the data and split it by conversation.
2. Train a simple word model as a baseline.
3. Train the teacher and check that it clearly beats the baseline on validation data.
4. Save the teacher's soft scores for the training messages and check them.
5. Train Kabir with the soft scores and the labels, and Kabir-Base with the labels only.
6. Freeze everything, then run the test once.

The training settings were not tuned. The project history shows that they were saved a few minutes after the training of the teacher had started, and before the teacher was checked, before any student was trained and before the test. They were not changed after that.

## Data for the keep decision

LoCoMo [2402.17753] has ten long conversations between two people. They were written by language-model agents and then checked and edited by people. For each question, the dataset names the messages that hold the evidence for the answer.

**Label.** A message is "worth remembering" (label 1) if it is evidence for at least one question. All other messages get label 0. This means "not known to be needed", not "useless". The labels come only from the dataset. No AI model gave a label.

**Split.** We split by whole conversation, in file order. No conversation is in two splits.

<!-- caption: Messages for the keep decision -->
<!-- table: keep_data -->

Short messages such as greetings can occur in several conversations. We removed Not measured yet [NM:data-removed] training messages because the same text also occurs in the validation or test conversations.

The models see only the text of one message. They do not see the speaker, the time or the messages before it.

## Models

<!-- caption: The four models -->
| Name in this report | What it is |
|---|---|
| DeBERTa-v3-base (teacher) | An open model with 12 layers, fine-tuned by us on the labels |
| Kabir (distilled) | The open model MiniLM-L6-H384 with 6 layers, fine-tuned by us on the teacher's soft scores and the labels |
| Kabir-Base (no distillation) | The same MiniLM-L6-H384, fine-tuned by us on the labels only |
| Word model (TF-IDF) | Counts of words and letter groups with logistic regression |

**Kabir is a fine-tuned open model.** Its starting point is `nreimers/MiniLM-L6-H384-uncased`. Others trained this model on large amounts of text, and we adapted it to our decision. The starting point of the teacher is `microsoft/deberta-v3-base`.

Each neural model reads up to 128 tokens in training. The state of the first token goes through dropout and one linear layer to a single number, the raw output. A longer text is scored in overlapping windows, and the highest value counts.

## How the teacher trains Kabir

<!-- figure: training -->

**Soft scores.** After its own training, the teacher scores each training message. Its raw output is divided by a temperature *T* and turned into a probability. A temperature above 1 pulls extreme scores towards the middle, so small differences between messages become easier to see.

**Loss.** For each message, Kabir minimises

    L = alpha * T^2 * KL(teacher_T || Kabir_T) + (1 - alpha) * CE(label, Kabir)

- *KL* measures how far Kabir's softened probability is from the teacher's. This is the **distillation loss**.
- *CE* is the usual loss against the true label. This is the **label loss**.
- *alpha* sets the share of each part. *T*² keeps the first part at a similar strength when *T* changes [1503.02531].

We use **T = 2** and **alpha = 0.5**, so both parts count half. Kabir-Base uses only the label loss, which is the same as alpha = 0. Messages with label 1 are fewer, so their label loss gets a higher weight, in all three neural models.

## Fair comparison

Kabir and Kabir-Base differ in one thing only: the teacher.

<!-- caption: Settings of the three neural models -->
| Setting | Teacher | Kabir | Kabir-Base |
|---|---|---|---|
| Training messages | Same | Same | Same |
| Order of the messages | - | Same for the same seed | Same for the same seed |
| Epochs | 4 | 6 | 6 |
| Messages in one step | 16 | 32 | 32 |
| Learning rate | 0.00002 | 0.00006 | 0.00006 |
| Dropout | 0.1 | 0.1 | 0.1 |
| Seeds | 0 | 0, 1, 2 | 0, 1, 2 |
| Soft scores of the teacher | - | Yes | No |

A **seed** fixes the random choices of a training run. Three seeds show how much the result changes by chance. The teacher was trained once, because it is much slower. All seeds of Kabir learn from this one teacher.

After each epoch the model is tested on the validation conversations, and the epoch with the best PR-AUC is kept.

## Checks that the distillation is real

| Check | What it shows |
|---|---|
| The teacher must beat the word model on validation by at least 0.03 in PR-AUC, with a 95% interval above 0 | There is something to learn from the teacher |
| The soft scores are finite, differ between messages, and belong to the right messages in the right order | The student does not learn from broken or mixed-up scores |
| Some messages are scored again, one at a time | The saved scores are correct |
| With alpha = 0 the training gives the same model as training on labels only | The two students differ only by the teacher |
| The distillation loss is finite and falls | Kabir really moves towards the teacher |
| Only the weights of the student change | The teacher stays frozen |

The first three checks run on the real data. The last three are automated tests with small models.

## Score and limit

The raw outputs are turned into calibrated scores with Platt scaling, fitted on validation data. The limit for "worth remembering" is the value with the best F1 on validation data. Each model has its own calibration and limit.

## Final test

Before the test, the hashes of the data, settings and weights of all models are saved. The seed for the application is chosen as well: it is the seed of Kabir with the best validation PR-AUC. The test program refuses to start if a file has changed or if the test has already run.

<!-- caption: Measures of the final test -->
| Measure | Meaning |
|---|---|
| Precision | Of the messages the model kept, the share that has label 1 |
| Recall | Of the messages with label 1, the share that the model kept |
| F1 | One number that is high only if precision and recall are both high |
| PR-AUC | Quality of the ranking over all possible limits; our main measure |
| Same decision | Share of test messages where the student decides like the teacher |
| Cohen's kappa | Agreement with the teacher beyond what chance would give; 1 is full agreement |
| Rank correlation | How similarly the student and the teacher order the messages |
| Parameters and file size | Size of the model |
| CPU p50 and p95 | Time for one message. Half of the messages are faster than p50, and 95% are faster than p95 |

Speed is measured on the CPU with 4 threads, one message at a time, with 50 warm-up messages and 1,000 measured ones. Splitting the text into tokens is included.

**When is a difference real?** We use one simple rule. A difference between Kabir and Kabir-Base can count only if it is larger than the larger of their two standard deviations over the seeds.

We also give intervals, computed from the saved scores. The test messages are drawn again 5,000 times, always the same ones for both models, and the middle 95% of the differences form the interval. It covers the choice of messages only. It does not cover the choice of the two conversations, and messages of one conversation are not independent.

We call a gain **proven on this data** only if the rule is met, Kabir is higher for every seed, and the intervals for PR-AUC and F1 both lie above 0. The models, data and settings were frozen before the test, but these rules for reading the result were not saved in the project before it. They are our way of reading the numbers, not a plan that was registered in advance. If a difference is not clear, this does not mean that two models are equal.

## Data for the relation decision

The second decision compares a new message with one stored memory:

<!-- caption: The four relations -->
| Relation | Meaning | Effect on the memory |
|---|---|---|
| NEW | About something else, or both statements stay true | Store as its own memory |
| SAME | Same fact, same value, other words | Merge, and keep all sources |
| ADDS_DETAIL | Same fact, still true, with more detail | Store and link |
| REPLACES | The old value is no longer true | Close the old memory, store the new one |

A program builds pairs of an old memory and a new message, so each label is known from the way the pair was made. The sentences come from templates that were written with AI help (gap G1). The pairs come in groups of four: one old memory with four new messages, one for each label. So the old memory alone cannot give the answer away. Topics, templates and names differ between the splits.

<!-- caption: Data for the relation decision -->
<!-- table: relation_data -->

Hard cases are pairs that look like a change but are not, such as past facts, temporary changes, plans, jokes and facts about other people.

**Check for shortcuts.** If a simple word model could find the answer from one text alone, the task would be too easy. We fixed the highest allowed values before the data existed. With four classes, guessing gives about 0.25.

<!-- caption: Word model on the relation pairs -->
<!-- table: relation_words -->

The pairs were generated by us, from sentence templates written with AI help. They are not real messages. The teacher, Kabir and Kabir-Base were trained on these pairs in the same way as for the first decision. All limits were chosen on validation data, and the models were frozen before the final test, which ran once.
