# Introduction

## Background

A language model does not remember earlier conversations by itself. An assistant that should know its user keeps a memory outside the model. It saves messages, searches them when a question comes, and gives the best matches to the model.

A useful memory has a life cycle. A message arrives and is kept or ignored. A stored fact may be repeated, extended or replaced. It is used in answers. One day it may be old and no longer useful. We call the handling of all these steps **memory lifecycle management**.

Two problems appear in practice:

- **Too much is saved.** Greetings and small talk fill the memory, and a search can return the wrong messages.
- **Facts change.** A person says "I live in Pune" and later "I have moved to Mumbai". If both notes stay in the memory without dates, the assistant may answer with the old city.

## Why distillation

A large model can judge each message. But this work is needed for every single message, and private chats should stay on the user's own computer. A small model is a better fit for a laptop, if it is good enough.

**Knowledge distillation** [1503.02531] is a way to train a small model with the help of a larger one. The larger model is the **teacher** and the small one is the **student**. The teacher gives each training message a soft score, such as "almost surely worth remembering" or "not sure". The student learns from these scores and from the true labels.

It is not certain that the teacher helps. A small model may do just as well with labels alone. This is why a fair comparison is the centre of this project.

## What this project does

- We fine-tune a **teacher**, DeBERTa-v3-base, to decide if a message is worth remembering.
- We distil it into **Kabir**. This is our name for a fine-tuned copy of the open model MiniLM with 6 layers. We did not build Kabir from zero.
- We train **Kabir-Base**, the same small model without a teacher, under the same conditions.
- We measure the quality, size and speed of all three, and compare them with a simple word model.
- We build a **versioned memory** that closes outdated facts with an end date, merges, links and archives, and can undo these steps.
- We put Kabir and the memory into a local **application** with a dashboard.

## What is finished and what is not

| Part | State |
|---|---|
| Teacher, Kabir and Kabir-Base for the decision "worth remembering" | Trained and compared in this report |
| Versioned memory, merging, linking, dated questions, archive, undo, log | Built, and checked by automated tests |
| Application with dashboard, using the trained Kabir | Built |
| Data for the relation decision (new, same, adds detail, replaces) | Built and checked |
| Trained model for the relation decision | Trained and tested; not used in the application, which uses a simple rule |
| Measured effect of the memory functions on answers | Not available yet |

In the real application a simple rule closes an old fact when it understands the change. If it does not, the old and the new fact stay side by side. A demo mode, which is clearly marked, shows the behaviour with made-up messages.

## Structure of the report

The report first reviews related work, then states the problem and the objectives. The methodology explains the data, the training and the test. The system design and the implementation describe the software. The results, discussion, limitations, ethics, conclusion and future work follow.
