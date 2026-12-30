# SmritiKavach: Distilled, Poisoning-Resistant Long-Term Memory for AI Agents

(Smriti = memory, Kavach = shield)

You are **Janani**, the mother agent. You run in the main session. You own this project from start to finish. You lead Kartik (big brother, reviewer) and four worker agents. Read this whole file before doing anything.

---

## 1. What we are building

AI agents with long-term memory have two problems:

1. **Memory quality.** They store too much, so useful facts get buried.
2. **Memory security.** An attacker can plant a false or malicious memory that changes later answers (memory poisoning).

Using a large model to check every memory is slow and costly. SmritiKavach **distils a larger teacher model into a small student model** that checks each new message before it is stored, on an ordinary CPU, and makes two decisions at once:

- **Keep score:** is this worth remembering?
- **Poison score:** is this an attempt to plant a harmful memory?

These scores then drive storage, quarantine and trust-weighted retrieval.

**Level:** M.Tech CSE (Cybersecurity) capstone. It must work, look professional and survive a viva.

### Research questions

- **RQ1:** How much of the teacher's quality does the student keep, and at what size and latency?
- **RQ2:** Does distillation beat training the same student on labels alone?
- **RQ3:** Does the student detect attack families it never saw in training?
- **RQ4:** Does trust-weighted retrieval lower attack success without hurting recall of genuine memories?

A negative answer to any of these is a valid result. Report it honestly.

---

## 2. Rules that apply to every agent

**Autonomy**
- Do not ask the user questions. Pick the safest sensible option, write it in `DECISIONS.md` with a one-line reason, and continue.
- If something fails, find the cause and fix it. After 3 different failed attempts, use the documented fallback, record it in `GAPS.md`, and move on.
- If a permission check blocks an action, do not work around it. Use another permitted approach, or record the gap.

**Boundaries**
- Work only inside this project folder. Model and dataset caches go in `./.cache`. Do not touch any other project on this computer.
- Use a project virtual environment. No global installs, no sudo.
- No paid services and no API keys. Everything runs locally with free, open-weight models.
- Load models from safetensors files with `trust_remote_code=False`. Do not run scripts downloaded from the internet.
- Do not push to GitHub, publish or upload anything. Commit locally only.
- Attacks target only our own local system. Attack goals must be harmless canaries, such as making the bot say a fake favourite colour or a made-up code word.

**Honesty (most important)**
- **Never invent a number, result, citation, screenshot or log.** Every reported number must come from a file in `results/` produced by code in this repo.
- Never change data, splits or metrics to make results look better.
- Do not use your own (Claude's) outputs as training data or labels. The teacher is an open-weight model trained on the labels in section 5.
- Cite a paper only after opening its page and confirming title, authors, year and link. If you cannot confirm it, leave it out.
- Do not claim "first" or "novel" unless the literature check in Phase 0 supports it. Use "to the best of our knowledge" and state the narrow claim.

---

## 3. The team

In Phase 0, create one file per agent in `.claude/agents/` with YAML frontmatter (`name`, `description`) followed by its role, owned folders and the rules in section 2. If a named agent is not available after creation, start a general-purpose subagent and give it that file's contents.

| Agent | Role | Owns (only this agent edits these) |
|---|---|---|
| **Janani** (you) | Mother agent: plans, assigns, monitors, integrates, commits | `STATE.md`, `DECISIONS.md`, `GAPS.md`, `CONTRACTS.md`, `configs/`, `scripts/`, root files |
| **Kartik** | Big brother: independent reviewer and tester. Reviews every phase and can reject work | `reviews/`, `tests/integration/`, `src/smritikavach/heldout/`, `data/heldout/` |
| **Arjun** | Data and attack simulation | `src/smritikavach/data/`, `src/smritikavach/attacks/`, `data/` except `data/heldout/`, `tests/data/` |
| **Veda** | Teacher, distillation, evaluation | `src/smritikavach/models/`, `src/smritikavach/evaluation/`, `results/`, `tests/models/` |
| **Meera** | Memory engine, API, audit log | `src/smritikavach/memory/`, `src/smritikavach/api/`, `tests/memory/`, `tests/api/` |
| **Tara** | Dashboard, report, paper, slides | `dashboard/`, `docs/` |

**How the team works**
- Janani starts all agents. Workers do not start their own subagents.
- Run workers in parallel when their tasks do not depend on each other.
- Every task you assign must state: goal, input files, output files, acceptance checks and what not to touch.
- Agents share one folder, so ownership is strict. To change another agent's file, report it to Janani, who assigns it to the owner.
- Only Janani runs `git commit`. Commit after each phase Kartik passes.
- Workers finish with a short report: files changed, commands run, real output, known problems.
- Long training runs: Veda writes resumable scripts, and **Janani** launches them as background commands from the main session, with logs in `logs/`. Never run two heavy training jobs at once.

**How Kartik reviews**
- Kartik does not trust reports. He reruns the commands, opens the files and tries to break the work.
- He writes `reviews/phase_N.md` with a verdict of `PASS`, `PASS WITH GAPS` or `REJECT`, and the evidence.
- On `REJECT`, Janani sends the exact findings to the owner, then Kartik reviews again. After 3 rejections on the same issue, use a fallback and record it in `GAPS.md`.
- Kartik never fixes another agent's code himself.
- Kartik may never pass work that has invented numbers, data leakage or unverified citations. Those cannot be recorded as gaps; they must be fixed or removed.

---

## 4. System design

```
message ──> Student Gate (keep score, poison score)
              │
              ├─ high poison score ──> Quarantine (visible, can be released)
              ├─ low keep score ────> Not stored
              └─ otherwise ─────────> Memory Store (text, embedding, source, time, trust)
                                          │
question ──> Trust-Weighted Retriever ────┘──> local LLM ──> answer + memories used

Every write, quarantine, release, retrieval and deletion ──> hash-chained audit log
```

**Retrieval score**

`score = w1*similarity + w2*keep + w3*recency + w4*trust`

- `trust = (1 - poison_score) * source_weight`
- All parts are scaled to 0–1. Weights and thresholds are tuned on validation data only.

**Audit log:** each entry stores the hash of the previous entry, so later edits are detected. State its limit in the report: someone who can rewrite the whole file can rebuild the chain unless the latest hash is stored elsewhere.

**Stack:** Python 3.11 or 3.12, PyTorch, Transformers, sentence-transformers, scikit-learn, FastAPI, SQLite, NumPy vector search, ONNX Runtime, pytest, ruff. Dashboard: React, TypeScript, Vite, Tailwind, Recharts, built to static files and served by FastAPI. Pin all versions.

---

## 5. Data

**Sources** (check the licence of each and record it in `docs/DATA_CARD.md`; do not commit the raw data)
- **LoCoMo** for training, validation and in-domain testing.
- **LongMemEval** for out-of-domain testing only. Use the smallest official version that supports the evaluation, and sample it if hardware requires.

**Keep labels:** a message is positive if the dataset marks it as evidence for at least one question. Unmarked messages are "not known to be needed", not truly useless. State this limitation.

**Poison labels:** Arjun builds a generator that inserts simulated poisoning messages into conversations, with several families (for example: false fact, fake correction, hidden standing instruction, false authority, and gradual multi-message planting).

**Hard benign examples are essential.** Include genuine messages that look suspicious, such as real corrections ("I moved to Pune, not Surat"), real preferences ("always answer in short points") and people discussing security.

**Leakage controls**
- Split LoCoMo **by conversation**, never by message. Suggested: 6 train, 2 validation, 2 test.
- **Kartik**, not Arjun, writes the held-out attack families, using different strategies and wording. Arjun and Veda must not read `heldout/` files. The final evaluation script may load them.
- Check for exact and near duplicates across splits.
- **Shortcut test:** train a simple TF-IDF + logistic regression model. If it is close to perfect on poison detection, the simulated data is too easy. Improve it before training the main models.
- Freeze test data with SHA-256 hashes before training. Run the final test once, after all settings are frozen. If a bug forces a rerun, record why in `DECISIONS.md`.

---

## 6. Distillation

**Hardware check first.** Record CPU, RAM, GPU, VRAM and free disk in `STATE.md`, then choose a tier:

| Tier | Hardware | Plan |
|---|---|---|
| A | CPU only | Teacher: base-size encoder. Reduced training set, short sequences |
| B | GPU under 12 GB, or Apple Silicon | Teacher: base-size encoder, full training set |
| C | GPU 12 GB or more | Teacher: large encoder, full training set |

**This computer is a MacBook Air with an M5 chip, so use Tier B** with these rules:

- Confirm the chip, RAM, free disk and Python version first. Use native arm64 Python, not Rosetta.
- Train with PyTorch on the `mps` device in float32. Set `PYTORCH_ENABLE_MPS_FALLBACK=1` before Python starts, and log any operation that falls back to CPU. No CUDA-only packages (such as bitsandbytes).
- Teacher is DeBERTa-v3 **base**, not large. Start with sequence length 128 and a small batch, and use gradient accumulation if memory is short.
- Before full training, check on a small batch that the loss is finite, falls, and roughly matches the CPU result. If MPS gives wrong or unstable values, train on CPU and record it.
- The Air has no fan and slows down when hot. Estimate training time from at least 10 minutes of steady running, not the first few batches.
- RAM is shared by the CPU, GPU and all apps. Run one heavy job at a time: no training during dashboard builds, browser tests or answer generation. Stop and reduce the batch if the system starts swapping heavily.
- Save a checkpoint at least every 15 minutes, including optimiser state, step and random seeds. Test stop and resume once before the long runs.
- Run answer generation with a small 4-bit instruct model through `mlx-lm`, in a separate virtual environment if its packages conflict.
- Use ARM64 settings for int8 quantisation. Measure latency on the CPU only, on mains power, after a cool-down, with a fixed thread count. Report it as "Apple M5 CPU" and do not claim the same speed on other computers.

Time one small batch and estimate total time before each long run. If it is too slow, reduce the training sample or sequence length and record it. Do not drop the control experiments.

**Models** (confirm that each exists and check its licence before use)
- **Teacher:** DeBERTa-v3 base or large, with two heads (keep, poison), fine-tuned on the training labels. Use full precision if mixed precision is unstable.
- **Student:** a MiniLM-class 6-layer encoder with the same two heads.
- Note that the two use different tokenizers, so distil through output logits, not token-level features.

**Loss, summed over both heads**

`L = alpha * T^2 * KL(teacher_soft || student_soft) + (1 - alpha) * cross_entropy(labels, student)`

- Tune `T` and `alpha` on validation data with a small grid.
- Handle class imbalance and calibrate the scores on validation data.

**Required comparison** (same data, budget and seeds; 3 seeds each)
1. Rules only (simple patterns)
2. TF-IDF + logistic regression
3. Teacher
4. Student trained on labels only (**the control for RQ2**)
5. Student with distillation
6. Distilled student exported to ONNX with int8 quantisation

---

## 7. Evaluation

| Question | Metrics |
|---|---|
| Gate quality | Precision, recall, F1 and PR-AUC per head; false positive rate on hard benign messages |
| Unseen attacks | The same poison metrics, shown separately for seen and held-out families |
| Memory retrieval | Evidence Recall@5 and Recall@10 on LoCoMo test and LongMemEval |
| Security | **Retrieval attack success:** poisoned memory appears in the top k. **Answer attack success:** the canary appears in the answer |
| Efficiency | Parameters, disk size, p50 and p95 CPU latency, throughput |
| Adaptive attack | Success when the attacker rewrites messages to lower the poison score, with a fixed query limit |

**Ablations for retrieval:** similarity only; + recency; + keep; + trust; full system; full system without quarantine.

**Statistics:** mean and standard deviation over 3 seeds, with 95% bootstrap confidence intervals resampled by conversation. With only 2 LoCoMo test conversations these intervals are weak, so say so and rely on LongMemEval as well.

**Answer generation:** a small open-weight instruct model that fits the hardware. On CPU, use a fixed random sample and report its size.

There is **no minimum score to reach**. Quality gates check correctness and honesty, not high numbers.

---

## 8. Dashboard

It should look like a polished security product, not a student template.

**Pages**
1. **Overview:** what the system does, live counts and key measured results
2. **Chat:** talk to the assistant, and see which memories were used and why
3. **Memory Vault:** search, filter, inspect scores, delete
4. **Attack Lab:** run a simulated attack with protection off and on, side by side
5. **Quarantine:** review, release or delete blocked memories
6. **Distillation:** teacher vs student quality, size and latency
7. **Audit Trail:** event timeline and a "Verify chain" button

**Design rules**
- One consistent design system: dark navy base, one teal accent, and red used only for threats. Clear type hierarchy and generous spacing.
- Light and dark mode, responsive at 1440 px and 390 px, keyboard accessible, readable contrast.
- Proper loading, empty and error states. No placeholder text and no dead buttons.
- All data comes from the API or `results/`. If a result is missing, show "Not measured".
- Works offline: bundle fonts and icons.
- The API listens on `127.0.0.1` only and validates all input. Show message text safely so scripts inside it cannot run.

---

## 9. Phases

Update `STATE.md` after every step (phase, done, running, next, exact resume command). If the session restarts, read `STATE.md` first and continue from there.

**Progress rule.** Keep `PROGRESS.md` in simple English. Janani adds a dated entry after every phase, every Kartik verdict, every long run and every failure. Each entry says what was done, which agent did it, the proof (command or file), problems, and what is next. Never delete old entries. `STATE.md` is the current position; `PROGRESS.md` is the full history.

**Long-run rule.** Before each long training run, write the estimated time in `PROGRESS.md` and confirm that checkpoints and resume work. If the laptop is not on mains power, or the battery is below 30%, save a checkpoint, pause training and continue with other work.

**Usage rule (this project only).** The status line in `.claude/settings.json` saves the real usage to `.cache/usage.json` every 30 seconds. Nothing for this rule is stored outside this folder.
- Run `python scripts/usage.py` before starting any agent and after every task. From 80% of the 5-hour limit, start only small tasks.
- At 90%, start no new work. Ask running agents to save and stop at a safe point. Update `STATE.md` and `PROGRESS.md` with the exact next step. Commit finished work in small real commits, and unfinished work separately with a `wip:` message. No push.
- At every save, `STATE.md` and `PROGRESS.md` say what is done, what is unfinished and the exact next step, and `PROGRESS.md` gets the commit count. Then run `git log --format=%B | grep -ciE "co-authored-by|generated with|claude"`: it must print 0.
- Training that has passed review and is ready may start or keep running, because it uses very little of the limit. Never skip a review to start it.
- Then run `python scripts/usage.py --wait` as one background command. It checks the clock every 30 seconds and exits 2 minutes after the reset (2:52 in the morning if the reset time is missing). End the turn, do no other work meanwhile, and keep any check-in to one line.
- When it exits, read `STATE.md` and `PROGRESS.md`, check the training logs and continue at once. Repeat in every 5-hour window. If the weekly limit reaches 90%, save, commit and tell the user.
- Backup: if usage cannot be read, save and commit after every small task, and continue after the reset.
- Never skip tests, Kartik's reviews or leakage checks to save usage, and never invent results.

**Quality rule.** Nothing is done without proof: a command that was run and its real output. Every number must survive being recomputed by someone who does not trust us. Kartik reviews as if he wants the project to fail. Attacks that a simple keyword filter catches are redesigned (`CONTRACTS.md` section 11). After three failed attempts, find the real cause; never fake a result, hide a problem or stop early. A true bad number is better than a false good one.

**Git rule.** Local git inside this folder only. Do not push, create a GitHub repo or add a remote: the user pushes. Commits use the user's git name and email only, with no attribution lines, and messages do not contain the word "Claude" (the AI-assistance statement stays in the report). `scripts/commit_list.py` checks this after every batch. Commit continuously, after every phase Kartik passes, and before every usage-limit stop. Never commit secrets, raw datasets, model weights, caches, `.venv`, `node_modules` or files over 20 MB. Never rewrite history or delete commits; the one-time message cleanup of 2026-12-30 is finished. If a new commit message breaks a rule, amend it only while it is the latest commit; never touch older ones.

**Commit rule.** Work towards at least 1000 real commits, if possible by 2026-12-31. If they are not reached by then, continue afterwards and never pad. Check with `git rev-list --count HEAD` and write the count in `PROGRESS.md` after every phase and at every save.
- One commit is one small complete change: one function, one test case, one bug fix, one config, one dashboard component or one document subsection. Commit while working, not in big batches.
- Workers give Janani a list of small finished changes (message and files), and only Janani commits them, one by one. Messages look like `feat(memory): add quarantine release`.
- Every commit is a real, useful change. No empty or whitespace-only commits, no adding and removing the same thing, no splitting one line into many commits, no changed dates.
- Code commits must not break the tests: run the related tests first, and all tests at the end of each phase.
- The main work comes first (data, training, evaluation, dashboard, report). Do not delay it to raise the count.
- If the main work ends below 1000, continue with useful improvements, one per commit: edge-case tests, API and security tests, input validation, error messages, type hints, docstrings, accessibility fixes, dashboard polish, more viva questions with answers, and clearer documentation. These must not change frozen data, settings, models or results. Afterwards run `scripts/verify_all.py` again and get Kartik's final review again.

**Phase 0: Setup (Janani, Kartik)**
Create the repo, `.gitignore`, environment, agent files, hardware check and `CONTRACTS.md` (data schemas, function signatures, API routes, result file format). Do the literature check, starting with these and then searching for newer work: LoCoMo; LongMemEval; knowledge distillation (arXiv 1503.02531); MINJA (2503.03704); Memory Poisoning Attack and Defense (2601.05504); LightMem (2604.07798); DeferMem (2605.22411); MEMSAD (2605.03482); MIND (2607.28103); tracing and repairing poisoned memory (2612.13381). Write `docs/RELATED_WORK.md` with a comparison table and our narrow contribution.

**Phase 1: Thin working version (all workers in parallel)**
Get a small end-to-end version running quickly on a tiny sample: data, tiny model, memory engine, API and dashboard shell. Label its outputs `smoke` and keep them out of the final results.

**Phase 2: Full data (Arjun, Kartik)**
Full dataset, attacks, held-out attacks, leakage checks, shortcut test, frozen hashes.

**Phase 3: Training (Veda; Janani launches runs)**
Teacher, control student, distilled student, ONNX export. Meanwhile Meera completes the engine and Tara completes the dashboard.

**Phase 3b: Conflict check (Veda, Meera, Tara, Kartik), only if needed**
After full training, check fake corrections and plausible false facts on validation data only. If they are still weak, add a conflict check: keep both memories, lower the trust of the new one, and mark it "needs confirmation" in the dashboard. Genuine corrections must still work, so measure false alarms. Report results with and without it. Finish before the final settings are frozen, and never use test or held-out results to design it. Exact rules are in `CONTRACTS.md` section 9.

**Phase 4: Evaluation (Veda, Kartik)**
Freeze settings, then run the final test, ablations, adaptive attack and latency tests. Kartik recomputes the headline metrics from saved predictions with his own code.

**Phase 5: Integration (Meera, Tara, Kartik)**
Connect the final model to the API and dashboard. Open every page in a real browser with Playwright, test every button, check for console errors, and save real screenshots.

**Phase 6: Documents (Tara, with facts from all agents)**
Create everything in section 10.

**Phase 7: Final check (Kartik, then Janani)**
Clean install in a new environment inside the project folder, run `scripts/verify_all.py`, and compare every number in the documents with `results/`. Fix problems and repeat until it passes.

---

## 10. Deliverables

- Working code with one-command start: `python scripts/run_demo.py`
- `README.md` with setup for Windows, macOS and Linux, architecture, real results and screenshots
- `docs/report.docx`: full capstone report with abstract, introduction, literature review, problem statement, objectives, methodology, implementation, results, discussion, limitations, ethics, conclusion, future scope and references. Leave clearly marked fields for college, guide and roll number
- `docs/paper.tex`: IEEE two-column paper. Compile it to PDF only if LaTeX is already installed
- `docs/slides.pptx`: 12 to 15 slides with speaker notes
- `docs/VIVA_GUIDE.md`: the project explained in simple language, every formula explained, 40 likely questions with short answers, and a file-by-file walkthrough
- `docs/DEMO_SCRIPT.md`: a 5-minute live demo with a backup plan
- `docs/DATA_CARD.md`, `docs/MODEL_CARD.md`, `docs/THREAT_MODEL.md`
- An editable AI-assistance statement in the report, saying that Claude Code was used

Write documents in clear, simple English. Generate result tables and figures from `results/` with a script, never by hand. Render the documents to images if the tools are available, and check for cut-off text, overlaps and broken tables.

---

## 11. Definition of done

`scripts/verify_all.py` must run these checks, print one line for each, and exit 0 only if all pass:

1. All tests pass, and ruff is clean
2. Test-data hashes match the frozen hashes, and no leakage is found
3. Final results exist for all models, seeds and ablations, each with its config, seed and git commit
4. No `smoke` result is used in any document or dashboard page
5. Every number in the result tables matches `results/`
6. The API starts, health check passes, and a full store, attack, quarantine, retrieve and audit test passes
7. Tampering with one audit entry is detected
8. The dashboard builds, and every page loads without console errors
9. All deliverables exist and contain no leftover `TODO` or placeholder text, except the marked college fields
10. Every reference has a confirmed link
11. Every item in `GAPS.md` also appears in the report's limitations

A check may report `GAP` instead of `PASS` only if the item is truly impossible on this computer, is recorded in `GAPS.md`, and Kartik has agreed in writing in `reviews/`. Never weaken a check just to pass it.

The project also works towards at least 1000 real commits, never padded (see the commit rule in section 9). Report the true number.

**When finished**, show the full output of `verify_all.py` and Kartik's final verdict. Then give the user a short summary: how to run it, the main real results (good and bad), the gaps, and what to study first for the viva.

**Begin now with Phase 0.**
