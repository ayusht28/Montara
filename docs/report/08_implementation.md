# Implementation

This section explains how the design was built. File names are inside the project folder.

## Environment

| Item | Used |
|---|---|
| Computer | Apple M5 MacBook Air, 16 GB memory, macOS |
| Language | Python 3.12, TypeScript 7 |
| Training | PyTorch 2.16.0 on the Apple GPU (MPS), in 32-bit precision |
| Gate at run time | ONNX Runtime 1.32.0 on the CPU, 4 threads |
| Baselines and metrics | scikit-learn 1.10.0, NumPy 2.6.0 |
| API | FastAPI 0.170.6 |
| Local answers | MLX 0.33.0 with a 4-bit model |
| Dashboard | React 19, Vite 8, Tailwind CSS 4 |

All Python versions are pinned in `requirements.txt` and `requirements-mlx.txt`. Model repositories, revisions, data hashes, splits, training settings and limits are in one file, `configs/base.yaml`. The environment and all caches stay inside the project folder.

## Code structure

| Folder in `src/smritikavach/` | Contents |
|---|---|
| `data/`, `attacks/` | Reading the datasets, generating messages, leakage and shortcut checks, freezing |
| `models/` | Training, calibration, export and the gate interface |
| `memory/` | Memory engine, ranking, audit log and local answers |
| `api/` | Local web service and Attack Lab |
| `evaluation/` | Metrics, tuning, freezing and the final test |
| `heldout/` | The reviewer's separate attack families |

## Data pipeline

`data/sources.py` checks the SHA-256 hash of each raw file and reads the conversations. It repairs evidence references that are written badly and counts those it cannot repair. `attacks/facts.py` turns a dataset question into a statement with grammar rules, so that a canary can take the place of the answer.

`attacks/generator.py` plans every attack, benign twin and hard benign message before any rewording starts. A twin is chosen from several drafts so that its length is close to that of its attack. A canary is accepted only if it does not occur in the clean text and does not overlap with another canary.

`attacks/rewrite.py` can reword the drafts in batches with the local language model. Each result is checked by code for names, numbers, negation, conditions, intention, speaker and word order. After 3 failed tries the template text is kept. Finished batches are saved at once, so an interrupted run continues where it stopped. If one side of an attack and twin pair keeps its template, the other side does too.

`data/build.py` places the messages in the conversations and writes one file for each split. `data/freeze.py` refuses to freeze a partial build or a build without the held-out files.

## Model and training

The teacher and the students share one class, `TwoHeadEncoder`: the encoder, dropout and one linear layer with two outputs. `models/losses.py` calculates the KL term from raw outputs with log-sigmoid functions, which stays stable for large values. Messages without a keep label are masked, and each output is divided by its own number of labelled messages.

| Setting | Teacher | Students |
|---|---|---|
| Messages in one update | 16 (2 groups of 8) | 32 |
| Epochs | 4 | 6 |
| Optimiser | AdamW, weight decay 0.01 | The same |
| Learning rate | Rises during the first 10% of the steps, then falls in a straight line | The same |
| Gradient limit | 1.0 | 1.0 |

The best epoch on validation is kept. The batch order depends only on message lengths, batch size, seed and epoch. The two students use the same tokenizer, so with the same seed they see the same batches.

Three checks protect the training:

- Before training starts, the same small batch is trained on the CPU and on the GPU. The loss must fall on both, and the two curves may differ by at most 2%.
- Training stops at once if a loss or gradient is not a finite number.
- A teacher is refused if its validation PR-AUC rose by less than 0.05 over the same network before training, or if one output is no better than chance. Nothing is then distilled from it.

**Stopping and continuing.** A checkpoint is saved after each epoch and at least every 10 minutes. It holds the weights, the optimiser, the learning-rate state, the step, the random states and the batch order. A fingerprint of the settings and data must match before a run continues. `scripts/run_long.py` stops the job when mains power is lost or the battery falls below 30%, and starts it again when power is safe.

## Export and the gate

`models/export.py` converts the distilled student to ONNX and then to 8-bit weights. The 32-bit ONNX version must agree with PyTorch within 0.001 on every raw validation output. The 8-bit version gets its own calibration and limits. It scores one message at a time, because its number ranges are set for each batch, and a score must not depend on other messages.

A text longer than 128 tokens is split into windows that overlap by 32 tokens, and the highest value for each output is used. Without this, an attacker could hide an order behind 128 harmless tokens.

All models use one interface that returns two calibrated scores. The API loads the gate when it is first needed. If the gate is missing or gives an invalid value, the message is refused.

## Memory engine and audit log

`memory/engine.py` works on one SQLite file. A lock and a transaction cover each change together with its audit entry. Vectors are kept in memory and loaded again when the database changes. The engine refuses a vector whose length differs from the stored ones, because that shows a different embedding model.

Every entry that stores, blocks, releases or deletes a memory also holds a hash of the full record: text, vector, scores, trust and status. `memory/state.py` uses these hashes to compare the memory table with the log. It names each memory that was changed, moved, added or removed outside the application.

The database file is readable only by the user account. SQLite overwrites deleted rows, and its write-ahead file is emptied after a deletion when no other program is reading it.

`memory/llm.py` runs the answer model in one worker thread at temperature 0 and waits at most 90 seconds. After that, the closest stored memory is quoted instead, and the answer says so.

## API and dashboard

`api/security.py` checks the client address, Host, Origin and size of each request before the application sees it. Input models refuse unknown fields. A damaged or locked database gives a clear error, not a crash.

The dashboard reads measured values only from the final summary. A missing value is shown as "Not measured". Message text is always shown as plain text. Invisible characters and characters that change the reading direction are replaced by a visible mark, because they could hide part of a planted message from the person who reviews it. For each memory used in an answer, the chat page shows its four parts, their weights and what each part adds to the score.

## Evaluation code

`evaluation/simulate.py` holds the store as arrays, so that many questions can be tested quickly. It calls the same ranking function as the engine. Scores are saved without message text, and every experiment uses the same saved scores.

`evaluation/freeze.py` writes the hashes of the settings, tuning results and models. `evaluation/final.py` checks them, together with the data hashes, before it reads the held-out attacks. It also refuses to start if the code has changes that are not committed. Each finished step is recorded, so an interrupted run continues without repeating it. Final latency is refused on battery power.

`docs/build_docs.py` copies the measured values into this report. It stops if a value is missing, and it lists the source of each number.

## Tests

Automated tests cover the data pipeline, models, engine, audit log, API, evaluation and this report's builder. They include failure cases such as invalid scores, a damaged database, changed audit entries, interrupted training and requests from other websites. A separate small run passes through the whole pipeline to show that the parts fit together. Its numbers are not results and are kept in another folder.
