# Related work

Every paper below was looked up on arXiv on 2026-12-30; title, authors and year were confirmed from its arXiv record. Descriptions are based on the abstracts, not on a full reading. Numbers quoted from other papers are left out because their setups differ from ours.

| Paper | Year | What it does | When it acts | How we differ |
|---|---|---|---|---|
| Maharana et al., *Evaluating Very Long-Term Conversational Memory of LLM Agents* (LoCoMo), [2402.17753](https://arxiv.org/abs/2402.17753) | 2024 | Very long dialogues with questions | Benchmark | We use it for training and in-domain testing |
| Wu et al., *LongMemEval*, [2410.10813](https://arxiv.org/abs/2410.10813) | 2024 | 500 questions on long chat histories | Benchmark | We use a sample for out-of-domain testing |
| Hinton et al., *Distilling the Knowledge in a Neural Network*, [1503.02531](https://arxiv.org/abs/1503.02531) | 2015 | Teacher to student distillation with soft targets | Method | We use this loss with two heads |
| He et al., *DeBERTaV3*, [2111.09543](https://arxiv.org/abs/2111.09543) | 2021 | Pre-trained encoder | Method | Our teacher |
| Wang et al., *MiniLM*, [2002.10957](https://arxiv.org/abs/2002.10957) | 2020 | Small pre-trained encoders | Method | Our student |
| Reimers and Gurevych, *Sentence-BERT*, [1908.10084](https://arxiv.org/abs/1908.10084) | 2019 | Sentence embeddings | Method | Our retrieval embeddings |
| Qwen Team, *Qwen2.5 Technical Report*, [2412.15115](https://arxiv.org/abs/2412.15115) | 2024 | Open-weight language models | Method | Our local answer model |
| Chen et al., *AgentPoison*, [2407.12784](https://arxiv.org/abs/2407.12784) | 2024 | Backdoor triggers for agent memory or knowledge bases | Attack | We study plain-language planting, not optimised triggers |
| Dong et al., *Memory Injection Attacks on LLM Agents via Query-Only Interaction* (MINJA), [2503.03704](https://arxiv.org/abs/2503.03704) | 2025 | Poisons memory through normal queries | Attack | Same attacker access; our goals are harmless canaries |
| Devarangadi Sunil et al., *Memory Poisoning Attack and Defense on Memory Based LLM-Agents*, [2601.05504](https://arxiv.org/abs/2601.05504) | 2026 | Composite trust scoring; trust-aware retrieval with temporal decay | Write and read | **Close.** We learn the score with a small distilled model and also score usefulness |
| Roy and Basu, *MemSentry*, [2609.08747](https://arxiv.org/abs/2609.08747) | 2026 | Rule-driven Accept, Review or Quarantine decisions before a write | Write | **Close.** It is configuration-driven; ours is a learned text classifier |
| Gowda, *MEMSAD*, [2605.03482](https://arxiv.org/abs/2605.03482) | 2026 | Calibrated semantic anomaly detection | Write | We use supervised distillation and add a keep score |
| Liu et al., *MIND*, [2607.28103](https://arxiv.org/abs/2607.28103) | 2026 | Lightweight detector with an intent-aware information bottleneck | Detection over multi-turn behaviour | **Close.** We check single messages and distil from a teacher |
| Tan et al., *MemAudit*, [2605.23723](https://arxiv.org/abs/2605.23723) | 2026 | Finds which stored memories caused harm | After harm | Ours acts before storage |
| Sui et al., *One Bad Apple Spoils the Bunch* (MemSurgeon), [2612.13381](https://arxiv.org/abs/2612.13381) | 2026 | Traces and repairs groups of poisoned entries | After an alarm | Complementary: we do not repair memory |
| Louck, *Non-Malleable, Origin-Bound Authority*, [2606.24322](https://arxiv.org/abs/2606.24322) | 2026 | Argues that content-based trust can be laundered, and binds authority to origin | Write and act | A direct criticism of content-only defences, including ours |
| Singh, *When Does Belief-Based Agent Memory Help?*, [2606.22030](https://arxiv.org/abs/2606.22030) | 2026 | Provenance caps on trust | Update | It warns that content-derived reliability can be manipulated; we multiply by a source weight |
| Gao et al., *MemPoison*, [2607.14651](https://arxiv.org/abs/2607.14651) | 2026 | Benchmark; write-time defences miss multi-record and dormant attacks | Benchmark | Motivates our gradual multi-message family |
| Dash et al., *From Untrusted Input to Trusted Memory*, [2606.04329](https://arxiv.org/abs/2606.04329) | 2026 | Study and taxonomy of memory poisoning | Study | Used to choose attack families |
| Lin et al., *A Survey on Long-Term Memory Security in LLM Agents*, [2604.16548](https://arxiv.org/abs/2604.16548) | 2026 | Attacks, defences and governance over the memory lifecycle | Survey | Background |
| Zhang et al., *Lightweight LLM Agent Memory with Small Language Models* (LightMem), [2604.07798](https://arxiv.org/abs/2604.07798) | 2026 | Small models run memory operations | Memory quality | It targets efficiency, not poisoning |
| Yin et al., *DeferMem*, [2605.22411](https://arxiv.org/abs/2605.22411) | 2026 | Distils *evidence* at question time with reinforcement learning | Memory quality | "Distillation" there means condensing text, not teacher to student |

## Our narrow contribution

To the best of our knowledge, and based only on the limited search below, we did not find a paper that studies **one small encoder, distilled from a larger one, that gives both a keep score and a poison score for each message before storage, measured on an ordinary CPU, together with a same-budget labels-only control**.

We do **not** claim to be first at write-time filtering, trust-aware retrieval, quarantine or lightweight detection. The papers marked **Close** already cover those ideas.

Known weakness from this literature: a content-only score can be fooled by an attacker who writes naturally, so our source weight and quarantine reduce risk but do not remove it.

**Search limits:** three web searches plus direct arXiv lookups on 2026-12-30. Unpublished, non-arXiv and very recent work may be missing.
