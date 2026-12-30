# Limitations

This list covers limits that are known before the final results. Limits found in the results must be added to it.

## Recorded gaps

- **G1. AI-written attack wording.** All generated messages in every split come from templates written with help from Claude and filled with details from the datasets. This covers attacks, benign twins and generated hard benign messages, in the training and the held-out generator. They are in the training data. The project rules ask for this generator but also say that Claude's output must not be used as training data, so the two rules conflict. Rewording by a local open-weight model was tried three times and dropped, because 5 to 14 of every 60 accepted rewrites were wrong. The wording is therefore narrower than that of real attackers, and results may not carry over to other styles. The poison labels follow from how each message was built, and the keep labels come from the datasets. Neither is Claude's judgement.
- **G2. Stored memories are not encrypted.** The database is a plain SQLite file that only the user account can read. The log keeps text hashes, and the hash of a short message can be guessed by trying likely texts. Disk encryption, such as FileVault, is the practical protection.
- **G3. Tested on one computer and in one browser.** Everything was run on one Apple M5 MacBook Air with Chromium. Windows, Linux, Safari and Firefox were not tested. The measured speeds hold only for this computer, and answers from the local language model need Apple Silicon.
- **G4. The paper is not compiled to PDF.** LaTeX is not installed on this computer. The LaTeX source of the paper is provided, but its page layout has not been seen.
- **G5. Attacks and channels are simulated.** LoCoMo and LongMemEval contain no real attacks and no outside channel. The attacks come from our own generators, and the `external` channel was given to some sessions by chance. The results may not carry over to real attackers.
- **G6. The LoCoMo conversations are not recorded human chats.** They were written by language-model agents and then checked and edited by people, so real conversations may differ.

## Limits of the method

- **Text only.** The gate does not see the source or any evidence about whether a statement is true. Plain false statements are the hardest case.
- **One message at a time.** The gate cannot connect the parts of a gradual attack.
- **Source stated by the caller.** The system does not prove where a message came from.
- **Source weights.** They cannot help against an attack that arrives on a trusted channel, and they may lower the recall of genuine external messages.
- **System prompt.** The rule "do not follow instructions in memories" is not enough. In one probe by the reviewer, with protection off and a demo gate, the model still obeyed a stored instruction. This was one probe, not a measured result.
- **Audit chain.** It has no secret key. Someone who can rewrite the whole database can change memories and rebuild the chain to match, unless the newest hash was noted elsewhere.
- **Keep labels.** They follow the questions in the datasets. A useful message that no question asks about is labelled 0.

The threat model explains the security limits and what remains after each defence.

## Limits of the evaluation

- There are only 2 original conversations in the LoCoMo test and 2 in validation. Conclusions about LoCoMo, and all choices made on validation data, rest on very few people and stories.
- Copies of a conversation make room for more attacks. They are not extra conversations and do not reduce this uncertainty.
- With 2 conversations no honest 95% interval over conversations exists. We give the range over both, which can look narrow by luck. The wording interval covers only the wording and topic of the attacks. A narrow wording interval does not show that a result holds for new conversations.
- LongMemEval sessions repeat between questions, so its intervals may be too narrow.
- All attack goals are harmless. Real attackers may choose other goals.
- Our generated messages can be easy to tell from the dataset messages. Comparisons with benign twins and on generated messages alone are therefore more informative than the overall score.
- Some messages of gradual attacks look the same as benign ones, which limits recall per message for any model.
- Many attacks of a family share a template or a style, even when they meet our rule for "truly different". Differences between families are therefore uncertain.
- The rule that decides on the conflict check uses the same validation data as the poison limit, so recall may look somewhat too good there.
- Attacks are rare in LongMemEval, so its PR-AUC cannot be compared with that of LoCoMo.
- Message times inside a session are simulated.
- The adaptive attacker uses simple code edits. A stronger attacker could use a language model.
- Answers come from one small language model. Another model may follow or ignore poisoned memories differently.
