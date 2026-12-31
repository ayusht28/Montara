# Ethics

## Data and licences

- LoCoMo has the licence CC BY-NC 4.0, which does not allow commercial use. The dataset and texts made from it are not in our repository. Kabir was trained on LoCoMo, so the licence must be checked before anyone shares or uses the trained model.
- LongMemEval and the starting models of the teacher and of Kabir have the MIT licence. The search model and the answer model have the Apache 2.0 licence.
- No new personal data was collected, and no people took part in a study.

## Privacy

A long-term memory holds private information. The design keeps it under the control of the user:

- All models run on the user's computer. The running application sends no messages to an outside service.
- A message that is not kept is not saved. The log holds only its hash and scores.
- The user can see, archive and delete every memory. A deleted text is overwritten in the database.

Some risks remain. The stored text is not encrypted by the application, and there is no login.

A closed memory stays in the store. This is useful for questions about the past, but a person may want an old fact to be gone. So the user can always delete it.

## Mistakes and human control

The model will ignore some messages that matter and keep some that do not. The dashboard shows each score, and replaced, merged and archived memories can be brought back. A message that was ignored can only be entered again.

Our labels follow the questions of one English dataset. We did not test whether the model works equally well for different groups of people. Nobody should use it for decisions about health, money or law.

## Honest reporting

- All measured numbers in this report come from result files that the project's code wrote.
- The settings were not tuned, they were saved before any student was trained, and the test ran once.
- Negative results are reported, and unfinished parts are named as unfinished.
- The name Kabir stands for a fine-tuned open model. We do not claim to have built a language model.

## Use of AI in this project

Claude Code, an AI programming assistant, was used to write code, the sentence templates of the relation pairs, tests and drafts of the documents, under the direction of the student. Several AI agents had different roles, and one of them reviewed the work of the others. This review does not replace a review by the guide.

For the keep decision, Claude gave no labels and no training data: the labels come from LoCoMo, and the soft scores come from our own teacher model. For the relation decision this is different. Its pairs were built by our program from sentence templates that were written with help from Claude, although the project rules said that the assistant's texts should not be training data. The relation models are not used in the application, for another reason: they miss short chat messages. The student is responsible for the content of this report.
