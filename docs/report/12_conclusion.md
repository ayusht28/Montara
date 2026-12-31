# Conclusion

This project looked at how an AI assistant can manage its long-term memory on an ordinary laptop. The trained part answers one question for each message: is it worth remembering?

We fine-tuned a teacher, DeBERTa-v3-base, and distilled it into Kabir, a fine-tuned small open model. Kabir-Base, the same model without a teacher, shows what distillation adds.

- **RQ1.** Not measured yet [NM:rq1-short] Not measured yet [NM:rq1-ratio]
- **RQ2.** Not measured yet [NM:rq2-short] Not measured yet [NM:validation-short]
- **RQ3.** On generated data, Kabir gives fewer outdated answers than the rule, but not fewer than "newest wins". Distillation shows no gain for this decision, and the application keeps the rule.
- **RQ4.** On generated timelines, versions clearly help with questions about the past. Merging and linking show no gain.

These answers rest on two test conversations and on one setting of the loss. They should not be read as a general rule about distillation.

Beside the experiment, the project delivers a working local application. Kabir scores each message. The memory keeps dates, sources and links, answers questions about now and about a past date, and lets the user undo its changes. The part that connects both is a trained decision about how a new message relates to an old memory. It is the most important next step.
