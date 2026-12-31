# Optional safety part

This page is about one small extra. The project is about memory management and distillation. Safety is not a research question, and nothing on this page was measured.

## Why it matters at all

A stored message can influence later answers. If someone gets a false or harmful text into the memory, the assistant may repeat it days later.

## What is protected, and how

| Risk | What the application does | What remains |
|---|---|---|
| A stored text tells the assistant to ignore its instructions | With the safety switch on, a rule looks for a few typical phrases and holds such messages back. A person releases or deletes them | The rule misses other wording |
| A false fact in plain words | Nothing special. The user can see, archive and delete each memory | The system cannot know that the fact is false |
| Someone edits the database file | The log is a hash chain, and a check compares the memories with it | A person who can rewrite the whole file can rebuild the log, unless a hash was noted elsewhere |
| Someone reads the database file | Only the user account can read it | The file is not encrypted (gap G2) |
| A website calls the local service | The service listens only on this computer and checks where a request comes from | There is no login |
| A stored text breaks the prompt of the answer model | The prompt marks memories as data | A small language model may still follow an instruction |

## The switch

The check is **off by default**. Start the application with `MONTARA_SAFETY=1` to turn it on. It is a fixed list of phrases, not a trained model.

## What was stopped

The project first planned a trained detector for harmful messages. That work was stopped when the focus moved to memory and distillation (gap G7). Its data was too easy for simple word filters, so no result from it is used. The attacks were simulated (gap G5), and their goals were harmless made-up words.
