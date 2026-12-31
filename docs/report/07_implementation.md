# Implementation

## Environment

| Item | Used |
|---|---|
| Computer | Apple M5 MacBook Air, 16 GB memory, macOS |
| Language | Python 3.12, TypeScript |
| Training | PyTorch on the Apple GPU (MPS), in 32-bit precision |
| Kabir in the application | PyTorch on the CPU |
| Word model and measures | scikit-learn, NumPy |
| API | FastAPI |
| Local answers | MLX with a 4-bit model |
| Dashboard | React, Vite, Tailwind CSS |

All versions are pinned in `requirements.txt`, `requirements-mlx.txt` and `dashboard/package-lock.json`. Models, their exact revisions, data hashes, splits and training settings are in one file, `configs/base.yaml`. The names "Kabir" and "Kabir-Base" are also set there, in one place.

## Code structure

| Folder in `src/smritikavach/` | Contents |
|---|---|
| `data/` | Reading LoCoMo and LongMemEval, building and checking the relation pairs |
| `models/` | Training, distillation, calibration and testing |
| `memory/` | Memory engine, versions, ranking, forgetting, log and local answers |
| `api/` | Local web service |
| `attacks/`, `heldout/`, `evaluation/` | Parts of the earlier attack study, which was stopped |

## Distillation

`models/distill.py` holds the complete experiment. Each step is one command:

<!-- caption: Steps of the experiment -->
| Command | What it does |
|---|---|
| `data` | Reads LoCoMo, sets the labels, splits and saves the messages |
| `baseline` | Trains the word model |
| `teacher` | Trains the teacher and checks it against the word model |
| `soft` | Saves and checks the soft scores |
| `students` | Trains Kabir and Kabir-Base for each seed |
| `freeze` | Saves the hashes of data, settings and models |
| `test` | Runs the final test, once |

`models/distill_analysis.py` then computes the intervals from the saved scores. It trains and tests nothing again.

The teacher and the students share one class: the encoder, dropout and one linear layer. The optimiser is AdamW with a weight decay of 0.01. The learning rate rises during the first 10% of the steps and then falls in a straight line. Training stops with an error if a loss is not a finite number.

A model folder is published only when the run is complete. An interrupted run leaves no model and no report, so unfinished runs cannot enter the results. The soft scores are saved together with the message ids and the hash of the teacher. If the messages, their order or the teacher change, the scores are refused.

`load_kabir()` gives the application the same file that was tested. It compares the hash of the weights with the saved one and stops if they differ.

## Memory engine

`memory/engine.py` works on one SQLite file. Each change and its log entry are saved in one transaction. The engine asks the model for a keep score and, if a relation model exists, for the relation to similar memories.

- `memory/relation.py` chooses one action from the relation probabilities. It is a pure function: it changes nothing and always gives the same answer for the same input.
- `memory/forgetting.py` chooses which memories to archive. It is also a pure function.
- `memory/audit.py` and `memory/state.py` write and check the log.
- `memory/migration.py` converts a database from an earlier version, after checking it.
- `memory/demo.py` holds the simple rules of the demo mode.

An invalid score or a missing model gives a clear error, and nothing is stored. The application never replaces a missing model silently by the demo rules.

## API and dashboard

The API checks the size and the form of each request. The answer to a new message contains the keep score and the limit. The health route names the loaded model and gives the hash of its weights. The demo mode uses its own database, and the dashboard shows a warning.

The dashboard reads measured values only from the final result file. A missing value is shown as not measured.

The pictures show the application with the trained Kabir and made-up messages.

<!-- screenshot: chat | Chat: the keep score of a message, the decision, and the memories used for the answer. -->

<!-- screenshot: distillation_results | Distillation: the measured results in the dashboard. -->

<!-- screenshot: vault | Memory Vault: all stored memories with their status. -->

## Tests

<!-- caption: What the automated tests cover -->
| Area | Examples of what is tested |
|---|---|
| Distillation | The loss formula, alpha = 0, the frozen teacher, soft scores for the wrong messages, an interrupted run, a second final test |
| Memory | All four relations, messages in different orders, questions on the border of two periods, undo, archive, a failure during a change |
| Log | Changed, moved, added and removed memories |
| API | Wrong input, a missing model, a changed model file, demo mode |
| Relation data | Label rules, separate splits, planted leaks |
| Documents | Each measured number has a source, a missing value stops the final build |

These tests show that the software does what we designed. They do not show how good the decisions are. Only the measured results show that.

## Documents

A script writes this report, the paper and the slides. It copies each measured value from a result file and lists its source. The sentences that compare models in the abstract, results, discussion and conclusion are chosen by fixed rules from the same files. These rules were finished after the test. The final build stops if a value is missing.
