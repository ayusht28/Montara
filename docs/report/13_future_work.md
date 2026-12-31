# Future work

In order of importance:

1. **Train the relation decision.** Train the teacher and both students on the finished set of pairs for the four relations, test them once, and set the limit for REPLACES so that wrong replacements stay rare.
2. **Connect it to the application.** Then outdated facts are closed and repeated facts are merged with a trained model instead of demo rules.
3. **Measure the memory.** Use the prepared timelines of changing facts to measure outdated answers, wrong replacements and questions about the past. Compare with simple rules, and switch off one part at a time.
4. **Test on LongMemEval.** Use its questions on updated facts and on time as an outside test, without any training or tuning on it.
5. **Improve the distillation test.** Use soft scores from a teacher that did not see the same messages in training. Train several teachers, and try other values of the temperature and alpha on validation data.
6. **Use more conversations**, so that the result depends less on a few people and stories.
7. **Give the model context.** Let it read the message before, because short answers are hard to judge alone.
8. **Make Kabir smaller.** Convert it to 8-bit weights and test again.
9. **Protect the data.** Encrypt the database and add a login.
10. **Try it with real users**, with their consent, and ask whether the memory keeps what matters to them.
