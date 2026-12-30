# Introduction

## Background

A language model does not remember earlier conversations by itself. To act as a long-term assistant, an AI agent saves messages in a memory store. When a new question arrives, it searches the store, adds the best matches to the prompt and then answers.

This design has two problems.

**Memory quality.** If the agent saves everything, greetings and small talk compete with useful facts, and a search can return the wrong messages.

**Memory security.** Text in memory affects later answers. An attacker who gets one false message saved may change an answer days later, in a different conversation. This is called memory poisoning. It differs from an ordinary prompt attack because the harmful text stays in the store. MINJA shows that memory can be poisoned through normal queries, without direct access to the store [2503.03704].

## Our approach

A large model could check every message, but that costs time and computing power for each one. SmritiKavach uses knowledge distillation [1503.02531] instead. A larger encoder, the teacher, is trained on labelled messages. A much smaller encoder, the student, then learns from both the labels and the teacher's scores.

The student works as a gate in front of the memory store. For each new message it gives two scores in one pass:

- **Keep score:** is this message worth remembering?
- **Poison score:** does it look like an attempt to plant a harmful memory?

The memory engine uses the scores to store, discard or quarantine the message. It also uses them when it ranks memories for a question. Every change is written to a hash-chained audit log. A local dashboard shows the memories, the quarantine, the log and simulated attacks.

## Scope

The system runs on one ordinary laptop with free, open-weight models. It is tested on two public conversation datasets, LoCoMo [2402.17753] and LongMemEval [2410.10813], with simulated attacks added to them. The goal of each attack is harmless: it tries to make the assistant repeat a made-up word.

The project does not claim to stop all memory poisoning. The gate reads only the text of one message at a time, and text alone often cannot show that a statement is false. We therefore measure where the defence fails as well as where it works.

## Contribution

To the best of our knowledge, and based only on the limited search described in the literature review, we did not find a paper that studies one small encoder, distilled from a larger one, that gives both a keep score and a poison score for each message before storage, measured on an ordinary CPU, together with a same-budget labels-only control.

We do not claim to be first at write-time filtering, trust-aware retrieval, quarantine or lightweight detection. Earlier work already covers these ideas.

## Structure of the report

The report first reviews related work, then states the problem and the objectives. The methodology explains the data, models and test protocol. The system design describes the software, and the threat model says what is and is not defended. The results, discussion, limitations, ethics and conclusion follow.
