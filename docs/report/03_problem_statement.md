# Problem statement

## The problem

An assistant receives messages one after another. For each message it must decide:

1. **Keep:** is this message worth remembering?
2. **Relation:** if it is kept, how does it relate to what is already stored? It may be new, say the same, add detail, or replace an old fact.

Later, questions arrive. The assistant must find the memories that are true at the time the question asks about, which is usually now.

These decisions must be made on an ordinary laptop, for every message, and without sending private chats to a server.

## Why it is difficult

- **The future is unknown.** The decision is made before anyone knows which questions will come.
- **Most messages are not needed, but some are.** Only a minority of the messages in our data are marked as needed for a question.
- **Small signals matter.** "I used to live in Surat" and "I live in Surat" share most words but mean different things for the memory.
- **Mistakes have different costs.** An ignored fact is lost. A wrong replacement hides a fact that is still true.
- **Small models know less.** Speed and size are easy to improve. Quality is not.

## Formal statement of the trained decision

For a message with text *x*, a model gives a score *k(x)* between 0 and 1. If *k(x)* reaches a limit *t*, the message is kept. The label *y* is 1 if the LoCoMo dataset marks the message as evidence for at least one question, and 0 otherwise. The limit *t* is chosen on validation data.

We compare models by how well *k(x)* ranks the messages with *y* = 1 above the others, and by the decisions at the limit *t*.

## Research questions

| | Question | State |
|---|---|---|
| RQ1 | How much of the teacher's quality does the small student keep, and at what size and CPU speed? | Studied, for the keep decision |
| RQ2 | Does distillation beat training the same student on labels alone? | Studied, for the keep decision |
| RQ3 | Does a learned relation decision give fewer outdated answers and fewer wrong replacements than simple rules? | **Partly**, on generated data: fewer outdated answers than the rule, not fewer than "newest wins" |
| RQ4 | What does each part of the memory add, and does it hold on new topics and on LongMemEval? | **Partly**, on generated data: versions help. LongMemEval was not run |

A negative answer to any question is a valid result. RQ3 and RQ4 are answered only for data that we generated.
