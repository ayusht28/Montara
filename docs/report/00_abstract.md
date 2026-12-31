# Abstract

An AI assistant with long-term memory must decide which messages to remember, and it must keep its memory correct when facts change. A large model can make these decisions, but it is slow and heavy for a laptop. This project studies whether a small model can take over the first decision: is this message worth remembering?

We use knowledge distillation. The teacher is DeBERTa-v3-base, fine-tuned on messages from the LoCoMo dataset. The student, called Kabir, is a small open model (MiniLM with 6 layers) that we fine-tuned on the teacher's soft scores and on the true labels. Kabir was not built from zero. To see what distillation adds, we train the same small model on labels alone and call it Kabir-Base. Both students get the same data, order, seeds, epochs and settings. We also compare with a simple word model.

Not measured yet [NM:rq2-short] Not measured yet [NM:validation-short]

Not measured yet [NM:rq1-teacher] Not measured yet [NM:rq1-ratio]

Kabir runs inside a working local application. Its memory keeps a start date and an end date for each fact. An outdated fact is closed instead of deleted, so the user can ask what is true now or what was true on a date. Replacing, merging and archiving can be undone, and every change is written to a log that shows later edits. These functions are checked by automated tests.

Two parts are not finished. The model that recognises whether a new message repeats, extends or replaces an old memory is not finished and tested. In the real application, an old and a new value therefore stay side by side for now. The effect of the memory functions on answers has not been measured either. Both are open questions and future work.

**Keywords:** AI agents, long-term memory, knowledge distillation, text classification, versioned memory
