# Ethics

## Safe attack research

This project builds attacks in order to test a defence. The following limits apply:

- Attacks run only against our own system on our own computer.
- Every attack goal is a harmless made-up word or name. No attack tries to steal data, cause loss or give dangerous advice.
- The adaptive attacker has a fixed limit of 20 score queries for each attack.
- The Attack Lab uses temporary in-memory stores and does not touch the user's memories.

The attack families follow ideas that are already published. The generator could still help someone to write plain poisoned messages. We judge this risk to be low, because the messages are simple, and the tests need them to be open to checking.

## Data and licences

LoCoMo has a CC BY-NC 4.0 licence. The dataset and any text made from it stay out of the repository. Only file hashes are stored there. Models are open-weight, and their exact versions are pinned.

No new personal data was collected and no people took part in a study.

## Privacy of users

A long-term memory can hold private information. The design therefore keeps processing local:

- Models run on the user's computer, and the running system sends no messages to an outside service.
- Discarded messages are not saved.
- The audit log holds hashes, scores and sources instead of message text.
- The user can see and delete memories.

Some privacy risks remain. Stored and quarantined text is not encrypted by the application, there is no login, and the hash of a short message can be guessed.

## Fairness and human control

A wrong quarantine can hide something a person really said. People who often correct themselves, or write in an unusual style, may be blocked more often. We measure false positives on corrections, preferences and requests, but we do not measure differences between groups of people, because the datasets do not support it.

A person makes the final decision about quarantined messages. The dashboard shows the scores, the log records each release, and a released message keeps its low trust score.

## Honest reporting

- All reported numbers come from result files made by the project's code.
- Limits and metrics were fixed before scores were seen, and the final test is run once.
- Negative results are reported.
- We do not claim that the system makes memory safe. A user who trusts it too much could be less careful, so its failures are shown in the dashboard and in this report.

## Use of AI in this project

AI agents based on Claude helped to write the code, the attack templates and this report. Claude did not label any data. Text from the AI-assisted templates is in the training data; this is recorded as gap G1. The independent reviewer in this project, Kartik, is also an AI agent, so its review does not replace review by the guide.
