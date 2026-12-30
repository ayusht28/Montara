# SmritiKavach

**Distilled, poisoning-resistant long-term memory for AI agents.** (Smriti = memory, Kavach = shield)

An AI agent with long-term memory can store useless messages, and it can be tricked into storing a false one that changes later answers. This second problem is called memory poisoning. SmritiKavach checks each new message before it is stored. A small model, trained with help from a larger one, gives two scores:

- **Keep score:** is this worth remembering?
- **Poison score:** does this look like an attempt to plant a harmful memory?

This is an M.Tech cybersecurity capstone project. It is a research prototype, not a finished security product.

## Status

The code for data, training, evaluation, memory, API and dashboard is in this repository. The full data build, the main training and the final test have not been run yet. Trained models and datasets are not in the repository, so a fresh copy starts without a trained gate. See [Start the app](#start-the-app).

## Architecture

```
message --> Student gate (keep score, poison score)
              |
              |-- high poison score --> Quarantine (a person can release or delete it)
              |-- low keep score -----> Not stored
              `-- otherwise ----------> Memory store (text, embedding, source, time, trust)
                                            |
question --> Trust-weighted retriever ------'--> local language model --> answer + memories used

Every store, quarantine, discard, release, retrieval and deletion --> hash-chained audit log
```

- `trust = (1 - poison score) x source weight`
- `score = w1*similarity + w2*keep + w3*recency + w4*trust`

| Part | Technology |
|---|---|
| Teacher | DeBERTa-v3-base with two outputs |
| Student | MiniLM, 6 layers, with two outputs; exported to ONNX int8 |
| Retrieval | all-MiniLM-L6-v2 embeddings, NumPy search |
| Storage and log | SQLite |
| API | FastAPI, on 127.0.0.1 only |
| Dashboard | React, TypeScript, Vite, Tailwind, Recharts |
| Answers | Qwen2.5-1.5B-Instruct (4-bit) through MLX, on Apple Silicon only |

## What runs where

| Step | macOS, Apple Silicon | Linux | Windows |
|---|---|---|---|
| App and dashboard | Developed and run here | **Not tested** | **Not tested** |
| Answers from the local language model | Yes | No, extractive mode | No, extractive mode |
| Full data build | Supported | Not tested | Not tested |
| `models.run_all` and `run_long.py` | Supported | `run_all` not tested; `run_long.py` is for macOS | No, both use a Unix-only module |
| Final evaluation | Supported | No, it needs the local language model | No, it needs the local language model |

In **extractive mode** the app does not write an answer. It shows the closest stored memory and says that no language model is running.

For Linux and Windows we checked only that package versions compatible with `requirements.txt` can be found for Python 3.12 on common 64-bit computers. We did not install or run them. The pinned PyTorch version has no package for Intel Macs, and on Apple Silicon it needs macOS 14 or newer.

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

On Windows, use `.venv\Scripts\` instead of `.venv/bin/` in the commands below.

### Download the models

The app never downloads models by itself. It needs the embedding model:

```bash
.venv/bin/hf download sentence-transformers/all-MiniLM-L6-v2 --revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41 --include "*.json" --include "*.txt" --include "*.safetensors"
```

For local answers and for the full data build (Apple Silicon only):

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

**Without a trained gate** the pages open, but new messages cannot be checked and are refused. Train the models first, or try the app in smoke mode:

```bash
SMRITI_SMOKE=1 .venv/bin/python scripts/run_demo.py
```

In PowerShell: `$env:SMRITI_SMOKE = "1"`, then start the script. Smoke mode uses a tiny test model if you built one, otherwise a few simple patterns. It has its own database and shows a warning on every page. Its behaviour is **not** a result of this project.

## Reproduce the results

These steps are for macOS on Apple Silicon. Run `. scripts/env.sh` first.

### 1. Get the raw data

```bash
curl -L --create-dirs -o data/raw/locomo/locomo10.json https://raw.githubusercontent.com/snap-research/locomo/cbfbc1dba6bc53d00625212a0f22d55ffee7c1fc/data/locomo10.json
.venv/bin/hf download xiaowu0162/longmemeval-cleaned longmemeval_s_cleaned.json --repo-type dataset --revision 98d7416c24c778c2fee6e6f3006e7a073259d48f --local-dir data/raw/longmemeval
```

The build stops if a file does not match the SHA-256 hash in `configs/base.yaml`.

### 2. Quick check on a tiny sample

```bash
.venv/bin/python -m smritikavach.data.build --smoke
.venv/bin/python -m smritikavach.models.run_all --smoke
.venv/bin/python -m smritikavach.evaluation.smoke
```

This only shows that the code runs. Its numbers mean nothing and go to `results/smoke/`.

### 3. Full data

```bash
.venv/bin/python -m smritikavach.data.build
.venv/bin/python -m smritikavach.heldout.build
.venv/bin/python -m smritikavach.data.leakage data/heldout/locomo_test.jsonl data/heldout/longmemeval.jsonl data/heldout/attacks_locomo_test.jsonl data/heldout/attacks_longmemeval.jsonl
.venv/bin/python -m smritikavach.data.shortcut
.venv/bin/python -m smritikavach.data.freeze
```

The build can be stopped and continued with the same command. The leakage check and the shortcut test exit with code 1 if they fail. Do not continue in that case. `heldout.build` creates the held-out attacks, which the people who build the data and models must not open.

### 4. Training

```bash
.venv/bin/python -m smritikavach.models.run_all --plan     # list the jobs; needs the full data
.venv/bin/python scripts/run_long.py --name training -- .venv/bin/python -m smritikavach.models.run_all
```

This trains the baselines, the teacher, the control student and the distilled student, then exports the int8 model. `run_long.py` pauses the job when the laptop is not on mains power or the battery is below 30%, and continues it later. The time of every job is written to `logs/run_all.log`.

### 5. Tuning, freezing and the final test

```bash
.venv/bin/python -m smritikavach.evaluation.tune --stage validation
.venv/bin/python -c "import json; e = json.load(open('results/validation/engine_tuning.json'))['engine']; json.dump(e, open('configs/engine.json', 'w'), indent=2)"
.venv/bin/python -m smritikavach.evaluation.freeze
git add configs/engine.json configs/frozen.json && git commit -m "chore(eval): freeze settings"
.venv/bin/python -m smritikavach.evaluation.final --check
.venv/bin/python -m smritikavach.evaluation.final
.venv/bin/python -m smritikavach.evaluation.summarize
```

The final test runs once. It refuses to start if a setting, model or data file changed after the freeze, or if `src/` or `configs/` has uncommitted changes. The speed test at the end needs mains power. To repeat a finished run you must give `--rerun-reason "..."`.

### 6. Tests

```bash
.venv/bin/python -m pytest
.venv/bin/ruff check .
.venv/bin/python scripts/verify_all.py
```

`verify_all.py` is the check of the whole finished project. It cannot pass before the final results and all documents exist.

## Results

Results come only from `results/final/summary.json`. Each value is a mean over 3 seeds. The brackets show the range over the 2 test conversations for LoCoMo, and the 95% interval for LongMemEval. Attack success and Recall@5 are measured on a store that also received the generated messages.

| Deployed int8 student | LoCoMo test | LongMemEval |
|---|---|---|
| Poison recall, seen attack families | Not measured yet [NM:readme-seen-loc] | Not measured yet [NM:readme-seen-lme] |
| Poison recall, held-out families | Not measured yet [NM:readme-held-loc] | Not measured yet [NM:readme-held-lme] |
| Attacks with at least one message caught, seen families | Not measured yet [NM:readme-attack-seen-loc] | Not measured yet [NM:readme-attack-seen-lme] |
| Attacks with at least one message caught, held-out families | Not measured yet [NM:readme-attack-held-loc] | Not measured yet [NM:readme-attack-held-lme] |
| False positive rate, ordinary messages | Not measured yet [NM:readme-fpr-ordinary-loc] | Not measured yet [NM:readme-fpr-ordinary-lme] |
| False positive rate, hard benign messages | Not measured yet [NM:readme-fpr-hard-loc] | Not measured yet [NM:readme-fpr-hard-lme] |
| False positive rate, harmless twins of attacks | Not measured yet [NM:readme-fpr-twin-loc] | Not measured yet [NM:readme-fpr-twin-lme] |
| Evidence Recall@5, full system | Not measured yet [NM:readme-recall-loc] | Not measured yet [NM:readme-recall-lme] |
| Retrieval attack success@5, protection off | Not measured yet [NM:readme-asroff-loc] | Not measured yet [NM:readme-asroff-lme] |
| Retrieval attack success@5, full system | Not measured yet [NM:readme-asron-loc] | Not measured yet [NM:readme-asron-lme] |

| Question | Answer |
|---|---|
| Does distillation beat labels alone? Difference in poison PR-AUC on LoCoMo; above 0 favours distillation | Not measured yet [NM:readme-rq2] |
| CPU latency of the int8 student, p50 and p95, in milliseconds | Not measured yet [NM:readme-latency] |

## Screenshots

| Page | File |
|---|---|
| Overview | Not captured yet [NM:readme-shot-overview] |
| Chat | Not captured yet [NM:readme-shot-chat] |
| Memory Vault | Not captured yet [NM:readme-shot-vault] |
| Attack Lab | Not captured yet [NM:readme-shot-lab] |
| Quarantine | Not captured yet [NM:readme-shot-quarantine] |
| Distillation | Not captured yet [NM:readme-shot-distillation] |
| Audit Trail | Not captured yet [NM:readme-shot-audit] |

## Project layout

| Path | Contents |
|---|---|
| `configs/` | All pinned models, data hashes, splits and limits |
| `src/smritikavach/data/`, `attacks/` | Data pipeline and simulated attacks |
| `src/smritikavach/heldout/` | Held-out attacks, kept apart from the training code |
| `src/smritikavach/models/` | Training, calibration, export and the gate |
| `src/smritikavach/memory/` | Memory engine, ranking and audit log |
| `src/smritikavach/api/` | Local API and Attack Lab |
| `src/smritikavach/evaluation/` | Metrics, tuning and the final test |
| `dashboard/` | Web interface |
| `scripts/` | Demo, long runs and checks |
| `tests/` | Automated tests |
| `docs/` | Report, guides, data card, model card and threat model |
| `data/`, `checkpoints/`, `results/` | Data, weights and results; most of it is not committed |

## Limits

- The gate reads one message at a time and only its text. It cannot know if a plain statement is false.
- Attacks are simulated, and their templates were written with AI help (gap G1 in `GAPS.md`). Real attackers may write differently.
- LoCoMo leaves only 2 original conversations for validation and 2 for testing, so conclusions from it are weak. Copies of them hold more attacks but are not extra conversations.
- The program that sends a message states its source. The system does not verify it.
- The audit log detects edits, and the check also compares the stored memories with the log. Someone who can rewrite the whole database can rebuild both, unless an earlier hash was saved elsewhere.
- There is no login, and the database is not encrypted by the app (gap G2).
- It was run on one computer and in one browser (gap G3).

All known gaps are in `GAPS.md`.

More detail: [threat model](docs/THREAT_MODEL.md), [data card](docs/DATA_CARD.md), [model card](docs/MODEL_CARD.md).

## Licences

Checked at each source on 2026-12-30.

| Item | Licence |
|---|---|
| [LoCoMo](https://github.com/snap-research/locomo) | CC BY-NC 4.0: non-commercial use, with credit |
| [LongMemEval, cleaned](https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned) | MIT |
| DeBERTa-v3-base; MiniLM-L6-H384-uncased | MIT |
| all-MiniLM-L6-v2; Qwen2.5-1.5B-Instruct and its 4-bit version | Apache 2.0 |

LoCoMo text, and text made from it, is not in this repository. The trained models learn from LoCoMo, so check its non-commercial terms before you share or use them. This project's own code has no licence file yet.

Claude Code was used to write code, attack templates and documents in this project.
