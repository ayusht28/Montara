# Gaps
Every item here must also appear in the report's limitations.

- **G1. AI-written attack templates.** The attack generator's templates were written with help from Claude, and text made from them is in the training data. PROJECT.md asks for this generator but also says Claude's output must not be used as training data, so the two rules conflict. Effect: attack wording may be narrower than real attackers' wording. The final wording is partly rewritten by a local open-weight model, and labels come from the construction, not from Claude's judgement.
