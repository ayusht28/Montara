# Montara

**Facts change. Montara keeps up.**

Distilled memory lifecycle management for AI agents.

An AI assistant with long-term memory must decide what to remember, and it must handle facts that change. This B.Tech final-year project has two parts:

- **Kabir**, a small model that decides if a message is worth remembering. It learned from a larger teacher model by knowledge distillation.
- **A versioned memory** that gives each fact a start date and an end date. An outdated fact is closed, not deleted, and each step can be undone.

Everything runs on one laptop. No chat leaves the computer.

## Status

| Part | State |
|---|---|
| Teacher, Kabir and Kabir-Base for "worth remembering" | See [Results](#results) |
| Versioned memory: close, merge, link, archive, undo, questions about the past, log | Built and tested |
| Application with dashboard | Built |
| Model that decides if a message is new, repeats, extends or replaces a memory | **Not available yet.** The data for it is built |
| Measured effect of the memory on answers | **Not available yet** |

In the real application a simple rule closes an old fact when it understands the change. If it does not, the old and the new fact stay side by side. The [demo mode](#demo-mode) shows the behaviour with made-up messages.

## How it works

```
message --> Kabir: worth remembering? --no--> not stored
                     | yes
                     v
            compare with similar memories (simple rule; the trained model did not pass the review)
                     |
                     v
            versioned memory: store, merge, link or replace
                     |
question --> search what is true at that time --> rule, or the user's own words --> answer

Every change --> log with a hash chain
```

**The models**

| Name | What it is |
|---|---|
| DeBERTa-v3-base (teacher) | `microsoft/deberta-v3-base`, fine-tuned on labels |
| Kabir (distilled) | `nreimers/MiniLM-L6-H384-uncased`, fine-tuned on the teacher's soft scores and labels |
| Kabir-Base (no distillation) | The same small model, fine-tuned on labels only |

Kabir is a fine-tuned open model. It was not built from zero.

| Part | Technology |
|---|---|
| Kabir | PyTorch on the CPU |
| Search | all-MiniLM-L6-v2 embeddings, NumPy |
| Storage and log | SQLite |
| API | FastAPI, on 127.0.0.1 only |
| Dashboard | React, TypeScript, Vite, Tailwind |
| Answers | Qwen2.5-1.5B-Instruct (4-bit) through MLX, on Apple Silicon only |

## Results

Results come only from `results/final/distillation.json` and `distillation_analysis.json` beside it. The test ran once, on two conversations. Values of the students are given <!--NM:runs-->as a mean over 3 seeds<!--/NM-->, with the standard deviation after ±.

| Model | Precision | Recall | F1 | PR-AUC |
|---|---|---|---|---|
| DeBERTa-v3-base (teacher) | <!--NM:teacher-precision-->0.694<!--/NM--> | <!--NM:teacher-recall-->0.589<!--/NM--> | <!--NM:teacher-f1-->0.637<!--/NM--> | <!--NM:teacher-pr-auc-->0.725<!--/NM--> |
| Kabir (distilled) | <!--NM:kabir-precision-->0.645 ± 0.013<!--/NM--> | <!--NM:kabir-recall-->0.654 ± 0.046<!--/NM--> | <!--NM:kabir-f1-->0.649 ± 0.020<!--/NM--> | <!--NM:kabir-pr-auc-->0.714 ± 0.011<!--/NM--> |
| Kabir-Base (no distillation) | <!--NM:base-precision-->0.639 ± 0.024<!--/NM--> | <!--NM:base-recall-->0.651 ± 0.093<!--/NM--> | <!--NM:base-f1-->0.641 ± 0.033<!--/NM--> | <!--NM:base-pr-auc-->0.703 ± 0.010<!--/NM--> |
| Word model (TF-IDF) | <!--NM:words-precision-->0.611<!--/NM--> | <!--NM:words-recall-->0.636<!--/NM--> | <!--NM:words-f1-->0.624<!--/NM--> | <!--NM:words-pr-auc-->0.667<!--/NM--> |

- **Does distillation beat labels alone?** <!--NM:rq2-short-->Kabir reaches a test PR-AUC of 0.714 (standard deviation 0.011), Kabir-Base 0.703 (standard deviation 0.010). The gain is 0.011, about as large as the spread over the seeds, and Kabir is higher for 2 of 3 seeds. This is a small gain on this data, not a proven one.<!--/NM-->
- **On validation.** <!--NM:validation-short-->On the validation conversations, the two students were almost equal.<!--/NM-->
- **Against the teacher.** <!--NM:rq1-teacher-->The teacher reaches a test PR-AUC of 0.725. Its difference from Kabir is not clear on our test, which does not mean that the two are equal.<!--/NM-->
- **The model in the application.** <!--NM:app-seed-->The application uses seed 2 of Kabir. It had the best validation PR-AUC and was chosen before the test. On the test it reaches a PR-AUC of 0.705, the lowest of the Kabir seeds. We did not change the choice afterwards.<!--/NM-->
- **Size and speed.** <!--NM:rq1-cost-->Kabir is 8.1 times smaller than the teacher and 5.9 times faster on the CPU of our laptop. Kabir has 22,565,761 parameters and a file of 90.3 MB. The teacher has 183,832,321 parameters and a file of 735.4 MB. One message takes 4.59 ms with Kabir and 27.21 ms with the teacher (median).<!--/NM-->

## Setup

You need Python 3.11 or 3.12, Node.js 22.12 or newer (to build the dashboard), and an internet connection for the first setup. The project was developed with Python 3.12. Run every command from the project folder.

### macOS (Apple Silicon)

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip install --no-deps -e .
.venv/bin/python -m pip install -r requirements-mlx.txt   # optional: local language model answers
. scripts/env.sh                                          # in every new terminal
```

### Linux (not tested)

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip install --no-deps -e .
. scripts/env.sh                                          # use bash or zsh
```

### Windows PowerShell (not tested)

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pip install --no-deps -e .
$env:HF_HOME = "$PWD\.cache\hf"                           # in every new terminal
$env:PYTHONPATH = "$PWD\src"
```

If you rename or move the project folder later, run `bash scripts/after_rename.sh` once (macOS and Linux). It rebuilds `.venv` and tests the model and the app.

On Windows, use `.venv\Scripts\` instead of `.venv/bin/` in the commands below.

### Download the models

The app never downloads models by itself. It needs the embedding model:

```bash
.venv/bin/hf download sentence-transformers/all-MiniLM-L6-v2 --revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41 --include "*.json" --include "*.txt" --include "*.safetensors"
```

For local answers (Apple Silicon only):

```bash
.venv/bin/hf download mlx-community/Qwen2.5-1.5B-Instruct-4bit --revision 8b403126fc14f14cfc99bb4cfa72ecbc129ea677
```

For training only:

```bash
.venv/bin/hf download microsoft/deberta-v3-base --revision de19fe7db5162df5f3d8f0b41321c0267288fd74 --include "*.json" --include "*.model" --include "*.safetensors"
.venv/bin/hf download nreimers/MiniLM-L6-H384-uncased --revision 5d8f14272e893a90e67fab2fd6e54c8c1f723df2 --include "*.json" --include "*.txt" --include "*.safetensors"
```

These versions are pinned in `configs/base.yaml`.

## Start the app

```bash
python scripts/run_demo.py
```

If your system has no `python` command, use `.venv/bin/python`. The script uses the project's `.venv` if it exists, builds the dashboard on the first run, starts the API and opens `http://127.0.0.1:8000`. Press Ctrl+C to stop.

| Option | Meaning |
|---|---|
| `--port 8001` | Use another port |
| `--no-browser` | Do not open the browser |

**Without the trained model** the pages open, but new messages are refused. Train the model first, or use the demo mode.

### Demo mode

```bash
MONTARA_SMOKE=1 .venv/bin/python scripts/run_demo.py
```

In PowerShell: `$env:MONTARA_SMOKE = "1"`, then start the script. Simple rules take the place of the models. Try "I live in Pune.", "I have moved to Mumbai." and "Where do I live?". The mode has its own database and shows a warning on every page. Its behaviour is **not** a result of this project.

If the language model is not installed, the app shows the closest stored memory instead of a written answer and says so.

## Reproduce the results

These steps were run on macOS with Apple Silicon. Run `. scripts/env.sh` first.

**1. Get the data**

```bash
curl -L --create-dirs -o data/raw/locomo/locomo10.json https://raw.githubusercontent.com/snap-research/locomo/cbfbc1dba6bc53d00625212a0f22d55ffee7c1fc/data/locomo10.json
```

A step stops if a file does not match its hash in `configs/base.yaml`.

**2. Train, freeze and test**

```bash
.venv/bin/python -m montara.models.distill data       # messages, labels and splits
.venv/bin/python -m montara.models.distill baseline   # word model
.venv/bin/python -m montara.models.distill teacher    # teacher, and its check
.venv/bin/python -m montara.models.distill soft       # soft scores, and their check
.venv/bin/python -m montara.models.distill students   # Kabir and Kabir-Base, three seeds
.venv/bin/python -m montara.models.distill freeze     # save all hashes
.venv/bin/python -m montara.models.distill test       # final test, once
.venv/bin/python -m montara.models.distill_analysis   # intervals from the saved scores
```

The settings are in `configs/base.yaml`, under `distill`. The teacher must clearly beat the word model on validation, otherwise it is not distilled. The test refuses to start if a file changed after the freeze, or if it has already run.

**3. Tests and documents**

```bash
.venv/bin/python -m pytest
.venv/bin/ruff check .
.venv/bin/python docs/build_docs.py
.venv/bin/python scripts/verify_all.py
```

`verify_all.py` checks the whole finished project. It cannot pass before the final results and all documents exist.

## Screenshots

| Page | File |
|---|---|
| Chat | ![Chat page of the dashboard](docs/screenshots/chat.png) |
| Memory Timeline | ![Timeline page of the dashboard](docs/screenshots/timeline.png) |
| Memory Vault | ![Vault page of the dashboard](docs/screenshots/vault.png) |
| Distillation | ![Distillation page of the dashboard](docs/screenshots/distillation.png) |
| Safety | ![Safety page of the dashboard](docs/screenshots/safety.png) |

## Project layout

| Path | Contents |
|---|---|
| `configs/` | Pinned models, data hashes, splits and settings |
| `src/montara/models/` | Training, distillation and testing |
| `src/montara/memory/` | Memory engine, versions, forgetting and log |
| `src/montara/data/` | Reading the datasets, building relation pairs |
| `src/montara/api/` | Local API |
| `src/montara/attacks/`, `heldout/`, `evaluation/` | Parts of an earlier attack study that was stopped |
| `dashboard/` | Web interface |
| `scripts/` | Demo, long runs and checks |
| `tests/` | Automated tests |
| `docs/` | Report, slides, paper, guides, data card and model card |
| `data/`, `checkpoints/`, `results/` | Data, weights and results; most of it is not committed |

## Limits

- The relation model was trained and tested on pairs that we generated, not on real messages. The app does not use it and keeps a simple rule (gap G8). The whole memory was measured only on generated timelines (gap G9).
- The Chat often fails on new wording: it passed 22, 22, 20 and 18 of 40 conversations in four independent reviews (gap G12).
- The test has only two conversations, the labels are indirect, and the teacher has one seed (gap G10).
- Kabir reads one message at a time, in English only.
- Version 2 of the keep model and the test on LongMemEval were not completed and are future work (gap G13). The app and all results use version 1.
- There is no login, and the application does not encrypt the database (gap G2).
- It was run on one computer and in one browser (gap G3).

All known gaps are in `GAPS.md`. More detail: [data card](docs/DATA_CARD.md), [model card](docs/MODEL_CARD.md), [related work](docs/RELATED_WORK.md), [optional safety part](docs/THREAT_MODEL.md).

## Licences

Checked at each source on 2026-12-30.

| Item | Licence |
|---|---|
| [LoCoMo](https://github.com/snap-research/locomo) | CC BY-NC 4.0: non-commercial use, with credit |
| [LongMemEval, cleaned](https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned) | MIT |
| DeBERTa-v3-base; MiniLM-L6-H384-uncased | MIT |
| all-MiniLM-L6-v2; Qwen2.5-1.5B-Instruct and its 4-bit version | Apache 2.0 |

LoCoMo text, and text made from it, is not in this repository. The trained models learn from LoCoMo, so check its non-commercial terms before you share or use them. This project's own code has no licence file yet.

Claude Code was used to write code, sentence templates, tests and documents in this project.
