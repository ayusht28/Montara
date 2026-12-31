# Limitations

## Recorded gaps

These gaps have fixed ids, which are used in all project documents. The first three matter most for this report.

- **G8. No finished relation model.** The engine can close, merge and link facts. But the model that decides whether a message is new, repeats, extends or replaces a memory is not finished and tested. The data for it is built, but there is no test result. In the real application, repeated and outdated facts stay side by side. The full behaviour can be seen only in the demo mode with simple rules.
- **G9. The effect on the whole memory is not measured.** There are no results for outdated answers, facts at a past date, or the update questions of LongMemEval. Only the decision "worth remembering" was measured.
- **G10. Indirect labels, a small test and one teacher.** Label 0 means "no question in the dataset needs it", not "useless", so some counted mistakes are not real mistakes. The test has only two conversations, and so has the validation set. The result may differ for other people and topics. The teacher was trained with one seed, so the spread of Kabir does not include the effect of another teacher.
- **G11. Late messages about a value that came back.** If a fact goes back to an old value, and older messages arrive later than newer ones, a question about a past date can return two values. In a review with 300 random histories this happened for 20 of 685 questions about the past, and never when all values were different. The current value was always right. In the chat messages arrive in order.
- **G12. The Chat often fails on wording it has not seen.** An independent reviewer wrote three new lists of 40 conversations. The app passed 22, 22 and 20 of them; the goal was 36. In the third list, 5 of the 20 passed conversations also held a false claim, so the strict count is 15. Simple statements about home, work, name and age mostly work. Weak points are questions in other words, spelling mistakes in questions, and changes that are only hinted at. Some false claims were fixed after the third list, and no new list has measured the effect.
- **G1. Sentences written with AI help.** The relation pairs, and all messages of the earlier attack study, come from templates written with help from Claude. Their wording is narrower than that of real people. Their labels follow from how each pair or message was built, not from the judgement of an AI. **The teacher, Kabir and Kabir-Base were trained only on LoCoMo messages and labels, not on these sentences.**
- **G2. Memories are not encrypted.** The database is a normal file that only the user account can read. The log keeps hashes, but the hash of a short message can be guessed by trying likely texts. Encryption of the whole disk is the practical protection.
- **G3. Tested on one computer and in one browser.** Everything ran on one Apple M5 MacBook Air with Chromium. Windows, Linux, Safari and Firefox were not tested. The speeds hold only for this computer, and answers from the language model need an Apple computer with an Apple chip.
- **G4. The paper is not compiled to PDF.** LaTeX is not installed on this computer. The source of the paper is provided, but its page layout has not been seen.
- **G5. Attacks and outside messages are simulated.** The datasets contain no real attacks and no messages from outside sources. This matters only for the optional safety check, which was not measured.
- **G6. LoCoMo is not a record of real chats.** Language-model agents wrote the conversations, and people checked and edited them. Real private chats may be different, and this affects all results in this report.
- **G7. The attack study was not finished.** It was stopped when the project changed its focus to memory and distillation. In its last full trial, simple word filters still found too many of the attacks for three of five attack types, so the data was too easy. The safety check is therefore only an optional extra, and no claim is made about it.

## Other limits of the experiment

- **Few seeds.** Three seeds give only a rough idea of the spread. Our rule for a real difference is simple and is not a statistical test. The intervals cover the choice of messages, not of conversations.
- **The teacher scores its own training messages.** Its soft scores there may be too sure, which can make distillation weaker.
- **No tuning.** The temperature, alpha and learning rates were chosen once and not tuned. Other values might give better results for either student.
- **Validation data is used several times.** It selects the epoch, the calibration, the limit and the seed for the application.
- **One message at a time.** The models do not see earlier messages. "Yes, last Friday" can be important, but its text alone does not show it.
- **One almost equal message.** Repeated texts were removed, but not when they differ only in punctuation. One short message (three words) is therefore in both training and validation. The test is not affected.
- **English only.** Other languages were not tested.

## Other limits of the software

- **Untuned memory settings.** The ranking weights, the similarity limit and the limits for forgetting are starting values.
- **No smaller number format.** Kabir runs in 32-bit precision. An 8-bit version could be smaller and faster, but it was not made for this model.
- **No login.** Anyone who uses the same computer account can use the application.
- **No secret key in the log.** Someone who can rewrite the whole database can rebuild the log, unless a hash was noted elsewhere.
- **Instructions in stored text.** A stored text can contain an instruction, and the small language model may follow it, although it is told not to.
