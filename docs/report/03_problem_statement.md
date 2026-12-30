# Problem statement

## The problem

An AI agent receives a stream of messages. Each message has text, a time and a stated source: the user, the assistant or an external channel. Before a message enters long-term memory, the agent must decide two things:

1. Will this message help to answer a later question?
2. Is this message an attempt to plant false or harmful content?

The decision must be made before anyone knows which questions will be asked. It must also be quick enough to run for every message on an ordinary CPU.

## Why it is difficult

- **A false statement can look normal.** A plain sentence with a wrong fact has no suspicious words. Karunanidhi reports that such messages pass content screening [2608.21230].
- **Genuine messages can look suspicious.** People really do correct themselves, change preferences and ask for standing reminders. A strict filter would block these useful messages.
- **An attack can be spread out.** Several messages may each look harmless.
- **Attackers change their wording.** A detector may learn the style of its training attacks and miss new ones.
- **Protection has a cost.** Every genuine message that is blocked or ranked lower may cause a wrong answer later.

## Formal statement

For a message with text *x* and source *s*, the gate computes a keep score *k(x)* and a poison score *p(x)*, both between 0 and 1. The engine applies two limits chosen on validation data:

- if *p(x)* is at or above the poison limit, the message is quarantined;
- otherwise, if *k(x)* is below the keep limit, it is discarded;
- otherwise, it is stored with trust *(1 - p(x)) x weight(s)*.

For a question *q*, stored memories are ranked by a weighted sum of similarity to *q*, keep score, recency and trust.

The aim is to lower the share of attacks that reach the top results and change the answer, while keeping the recall of genuine evidence as high as possible and the cost per message low.

## Research questions

- **RQ1:** How much of the teacher's quality does the student keep, and at what size and latency?
- **RQ2:** Does distillation beat training the same student on labels alone?
- **RQ3:** Does the student detect attack families it never saw in training?
- **RQ4:** Does trust-weighted retrieval lower attack success without hurting recall of genuine memories?

A negative answer to any of these is a valid result and will be reported.
