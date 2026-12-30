# Limitations

This list covers limits that are known before the final results. Limits found in the results must be added to it.

## Recorded gaps

- **G1. AI-written attack templates.** The templates of both attack generators, training and held-out, were written with help from Claude, and text made from them is in the training data. The project rules ask for this generator but also say that Claude's output must not be used as training data, so the two rules conflict. The attack wording may be narrower than that of real attackers. Two facts reduce the effect but do not remove it: part of the final wording is rewritten by a local open-weight model, and labels come from how each message was made, not from Claude's judgement.

## Limits of the method

- **Text only.** The gate does not see the source or any evidence about whether a statement is true. Plain false statements are the hardest case.
- **One message at a time.** The gate cannot connect the parts of a gradual attack.
- **Source stated by the caller.** The system does not prove where a message came from.
- **Audit chain.** It has no secret key. Someone who can rewrite the whole database can rebuild it, unless the newest hash was noted elsewhere.
- **Keep labels.** They follow the questions in the datasets. A useful message that no question asks about is labelled 0.

The threat model explains the security limits and what remains after each defence.

## Limits of the evaluation

- LoCoMo gives two test conversations, so conclusions about it are weak.
- LongMemEval sessions repeat between questions, so its intervals may be too narrow.
- External channels are simulated. The datasets do not contain real forwarded or imported messages.
- All attacks are simulated and have harmless goals. Real attackers may choose other goals and other wording.
- The adaptive attacker uses simple code edits. A stronger attacker could use a language model.
- Latency is measured on one laptop model.
- Answers come from one small language model. Another model may follow or ignore poisoned memories differently.
