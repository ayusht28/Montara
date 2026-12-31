# Discussion

## RQ1: teacher and student

Not measured yet [NM:rq1-short] Not measured yet [NM:rq1-ratio]

This is the clearest practical result of the project: a large saving in size and time, without a clear loss of quality on this test.

For a laptop, speed and size matter for every message, while the teacher is needed only once, during training. How much quality is enough depends on the use. A missed fact cannot be found later. A needless memory only makes the search a little harder.

## RQ2: did distillation help?

Not measured yet [NM:rq2-short] Not measured yet [NM:on-validation]

We therefore do not say that distillation is needed for this task. Not measured yet [NM:agree]

Not measured yet [NM:reasons]

The comparison is fair in the sense that both students had the same conditions. It is also narrow. It covers one teacher, one small model, one dataset, one temperature and one value of alpha. Another setup could give another answer.

## Is a neural model needed at all?

Not measured yet [NM:word-model]

This comparison is easy to forget. A word model is small, quick to train and simple to explain, so it is the right starting point for a task like this.

## What the labels can and cannot tell

A message has label 1 if a question in LoCoMo needs it. A useful message that no question asks about has label 0. A model that keeps such a message is counted as wrong, although a person might agree with it. The measured precision is therefore partly a measure of the questions in the dataset.

## What this means for the application

Kabir decides alone what is remembered. The dashboard shows its score and the limit for each message, so the user can see close decisions.

The second half of the life cycle works, but it is weak. A rule closes old facts when it understands the wording. If it does not, "I live in Pune" and a later change both stay active, and a search can return the outdated city. The trained model reads more wordings on generated data, but it misses short chat messages and closes unrelated ones. Neither is good enough for free conversation. This is the most important weakness of the application today.
