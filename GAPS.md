# Gaps
Every item here must also appear in the report's limitations.

- **G1. AI-written attack templates.** The templates of both attack generators (training and held-out) were written with help from Claude, and text made from them is in the training data. PROJECT.md asks for this generator but also says Claude's output must not be used as training data, so the two rules conflict. Effect: attack wording may be narrower than real attackers' wording. The final wording is partly rewritten by a local open-weight model, and labels come from the construction, not from Claude's judgement.
- **G2. Stored memories are not encrypted.** The database is a plain SQLite file, private to the user account. The audit log keeps text hashes, and the hash of a short message can be guessed by trying likely texts. Disk encryption (FileVault) is the practical protection.
- **G3. Tested on one computer and one browser.** Everything was run on one Apple M5 MacBook Air with Chromium. Windows, Linux, Safari and Firefox were not tested. Speeds hold only for this computer, and local language-model answers need Apple Silicon.
- **G4. The paper is not compiled to PDF.** LaTeX is not installed on this computer, and PROJECT.md allows compiling only if it already is. The LaTeX source is provided, but its page layout has not been seen.
