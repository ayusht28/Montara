# Future work

In order of importance:

1. **Train the relation decision on short chat messages.** The present pairs are longer than what people type. A new version also needs a new final test.
2. **Connect it to the application** only when it passes a review with short messages and closes fewer unrelated memories.
3. **Measure the memory on real conversations** and on the update questions of LongMemEval.
4. **Finish version 2 of the keep model** (gap G13): messages before as context, several teachers, more unlabelled messages, and other values of the temperature and alpha, all chosen on validation data. It replaces version 1 only if it is better there and in the final test.
5. **Test on LongMemEval**, which was not completed in this project. Use its questions on updated facts and on time as an outside test, without any training or tuning on it.
6. **Improve the distillation test.** Use soft scores from a teacher that did not see the same messages in training.
7. **Use more conversations**, so that the result depends less on a few people and stories.
8. **Make Kabir smaller.** Convert it to 8-bit weights and test again.
9. **Protect the data.** Encrypt the database and add a login.
10. **Try it with real users**, with their consent, and ask whether the memory keeps what matters to them.
