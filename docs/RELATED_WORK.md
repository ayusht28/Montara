# Related work

Checked on arXiv on 31 December 2026. Each description below is based on the **abstract** of the paper, not on a full reading. Titles, authors and links are in `docs/report/references.json`.

## Closest work

| Paper | What its abstract describes | How this project differs |
|---|---|---|
| MemLoRA, arXiv 2512.04763 | Small language models with adapters, distilled separately for knowledge extraction, memory update and answering with memory. A second version handles images. Evaluated on LoCoMo | We distil a small **text classifier** that gives one score, "worth remembering". We train the same model without a teacher, with equal settings and three seeds, to see what the teacher adds. The abstract of MemLoRA does not mention such a control |
| SLICE-Mem, arXiv 2610.33015 | A compact classifier picks user messages that are worth keeping, without a generative model at run time | The same decision as ours. Our question is the effect of a teacher |
| A-MAC, arXiv 2603.04549 | Admission to memory as a separate decision from five factors, one of them judged by a language model. Evaluated on LoCoMo | We use one trained classifier and no language model |
| MemReader, arXiv 2604.07877 | A small distilled model extracts memories, and a larger trained model decides what to write | We do not extract or rewrite. We only decide whether to keep a message |

## Memory systems

| Paper | Idea |
|---|---|
| Mem0, arXiv 2504.19413 | Extracts, combines and retrieves important information; has a graph version |
| Zep, arXiv 2501.13956 | A knowledge graph that knows about time and keeps historical relations |
| ChronoMem, arXiv 2607.27773 | Version control for memory, with snapshots and rollback |
| FadeMem, arXiv 2601.18642 | Forgetting by decay, with conflict resolution and fusion by a language model |
| LightMem, arXiv 2604.07798 | Small language models for memory operations |
| Memory-R1, arXiv 2508.19828 | Reinforcement learning for add, update, delete or no change |

## Benchmarks

| Paper | Idea | Use here |
|---|---|---|
| LoCoMo, arXiv 2402.17753 | Very long conversations with questions | Our training and test data |
| LongMemEval, arXiv 2410.10813 | 500 questions on long chat histories | Planned outside test, not used for a result yet |
| Supersede, arXiv 2606.27472 | Updated facts, and a training environment for them | Background |
| Memora, arXiv 2604.20006 | A measure that lowers the score when outdated memory is used | Background |
| MEMFORGET, arXiv 2612.44150 | Benchmark for selective forgetting | Background |

## Methods we build on

- Knowledge distillation: Hinton et al., arXiv 1503.02531
- Teacher: DeBERTaV3, arXiv 2111.09543
- Student: MiniLM, arXiv 2002.10957
- Search: Sentence-BERT, arXiv 1908.10084
- Answers: Qwen2.5, arXiv 2412.15115

## Safety, for the optional part

- MINJA, arXiv 2503.03704: harmful records can be placed in a memory through normal questions.
- Karunanidhi, arXiv 2608.21230: false memories in plain words, which checks of the text alone can miss.

## What we do not claim

These ideas exist in earlier work, and we do not claim them as new: filtering before storage, facts with dates, versions of a memory, merging, forgetting, and distillation for memory.

## Limits of this search

We looked up eight known papers. Then we ran a few keyword searches on arXiv: agent memory with distillation, and long-term memory with admission or storage decisions. We read the titles of the results and only some abstracts. Work outside arXiv and very recent work may be missing. So this list cannot show that something is new.
