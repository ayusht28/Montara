# Literature review

The descriptions below are based on the abstracts of the papers, not on a full reading. We do not compare our numbers with theirs, because the test setups differ.

## Benchmarks for long-term memory

LoCoMo provides very long conversations with questions about them [2402.17753]. Its data marks which messages are needed to answer each question. We use these marks as labels. LongMemEval provides 500 questions on long chat histories, including questions about facts that were updated [2410.10813]. We plan to use it as an outside test.

Two newer benchmarks look at changing facts and forgetting. Memora covers conversations over weeks to months and measures whether agents rely on outdated memory. Its authors report frequent reuse of invalid memories [2604.20006]. MEMFORGET tests selective forgetting [2612.44150]. Both show that keeping a memory correct is still an open problem.

## Memory systems

- **Mem0** extracts, combines and retrieves important information from conversations. A second version stores it as a graph [2504.19413].
- **Zep** stores memory in a knowledge graph that knows about time and keeps historical relations [2501.13956]. Dated facts are therefore not a new idea of this project.
- **ChronoMem** adds version control to agent memory, with snapshots and a way back to an earlier state [2607.27773]. Our design keeps dates for each single fact instead.
- **FadeMem** lets memories fade with time, and resolves conflicts and combines memories with the help of a language model [2601.18642]. Our archive uses a much simpler rule.
- **LightMem** uses small language models for memory operations [2604.07798].

## Deciding what to remember

This is the area closest to our trained model.

- **A-MAC** treats admission to memory as a separate decision. It combines five factors, including one judgement by a language model, and is tested on LoCoMo [2603.04549].
- **SLICE-Mem** uses a compact classifier to find user messages that are worth keeping, without calls to a generative model at run time [2610.33015].
- **MemReader** trains two models for memory extraction. The smaller one is distilled, and the larger one decides what to write [2604.07877].

So a small classifier for this decision is not new either. Our question is narrower: does a teacher improve such a classifier, compared with the same classifier trained without one?

## Learning to update memory

**Memory-R1** trains a language model with reinforcement learning to add, update, delete or leave memories [2508.19828]. **Supersede** studies how agents fail to use the current value of a changed fact, and offers a training environment for this skill [2606.27472]. These works train generative language models. We plan a small classifier for the same kind of decision, but it has not been trained yet.

## Distillation

Hinton et al. train a small model to match the softened outputs of a larger one [1503.02531]. We use this method. Our teacher is based on DeBERTaV3 [2111.09543]. Our student is based on MiniLM, which is itself the product of a distillation of language models [2002.10957].

**MemLoRA is the closest work on distillation for memory** [2512.04763]. The differences are:

| | MemLoRA | This project |
|---|---|---|
| Small model | A small language model with added adapters | A small text classifier (encoder), fine-tuned as a whole |
| What is distilled | Three operations: knowledge extraction, memory update, and answering with memory | One decision: is this message worth remembering? |
| Output | Text | One score between 0 and 1 |
| Images | A second version handles images | Text only |
| Control without a teacher | Not mentioned in the abstract | The same small model, trained on labels only with three seeds |

MemLoRA covers much more of the memory life cycle. Our project is smaller, but it asks directly what the teacher adds.

## Other methods we use

Sentence-BERT [1908.10084] is the basis of the model that searches our memory. A Qwen2.5 model [2412.15115] writes answers on the laptop.

## Safety of memory

A stored message can influence later answers, so memory can also be attacked. MINJA shows that harmful records can be placed in a memory through normal questions [2503.03704]. Karunanidhi studies false memories in plain words, which checks of the text alone can miss [2608.21230]. Our application has a small optional check, and we make no strong claim about it.

## What this project adds

We do not claim a new method. Filtering before storage, dated facts, forgetting and distillation for memory all exist in earlier work. This project adds:

1. a controlled comparison of one small classifier with and without a teacher, on the same data, order, seeds and settings;
2. a complete local application around the trained model;
3. an honest record of what did and did not work.

**Limits of the search.** We looked up known papers on arXiv and ran a few keyword searches there on 31 December 2026. Not all results were read. Work outside arXiv and very recent work may be missing.
