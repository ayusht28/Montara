# Montara: five-minute live demo

*Memory that moves with you.* Montara is the new public name of SmritiKavach. The report and slides keep the old name.

The demo has two parts. The first shows the **real application** with the trained Kabir. The second shows how facts are replaced, in the **demo mode** with simple rules. Always say which one is on the screen.

## Before the demo

Do this at least 15 minutes early.

1. Connect the charger and close other heavy apps.
2. Open a terminal in the project folder. Start the real application:

   ```bash
   .venv/bin/python scripts/run_demo.py
   ```

3. Open a second terminal. Start the demo mode on another port:

   ```bash
   SMRITI_SMOKE=1 .venv/bin/python scripts/run_demo.py --port 8001
   ```

4. Check that the page at port 8000 names **Kabir** as the model. The page at port 8001 must show **"Demo rules, not the trained model"**.
5. Send one message in each window. The first one loads the models and is slower.
6. In the demo window, archive or delete old test memories, so that the example starts clean.
7. If the real memory holds private messages, do not show it. Delete them or use a fresh copy of the project.
8. Open the screenshots in `docs/screenshots/` as a backup.

## The demo

| Time | Window | Page |
|---|---|---|
| 0:00 to 0:30 | Real application | Chat |
| 0:30 to 1:40 | Real application | Chat |
| 1:40 to 2:30 | Real application | Distillation |
| 2:30 to 4:00 | Demo mode | Chat and Memory Timeline |
| 4:00 to 4:40 | Demo mode | Memory Vault |
| 4:40 to 5:00 | Real application | Safety |

### 0:00 The problem

**Say:** "An assistant with a long memory has two problems. It saves too much, and facts change. This project trains a small model for the first problem and builds a memory with dates for the second."

### 0:30 Kabir decides

**Do:**

1. In **Your message**, type `I started a new job as a nurse at the city hospital.` Click **Send**.
2. Point to **Is your message worth remembering?** Read the keep score, the limit and the decision aloud.
3. Type `Haha, okay!` Click **Send**. Read its score too.
4. Type `Where do I work?` Click **Send**. Point to **Memories used for the answer**.

**Say:** "This score comes from Kabir, a small open model that we fine-tuned. A larger model was its teacher."

**If a decision looks wrong:** say so. "This is a mistake of the model. The measured results show how often this happens." Do not try other sentences until one works.

### 1:40 Teacher, Kabir and Kabir-Base

**Do:** open **Distillation**. Show the diagram first, then the comparison.

**Say:** "Kabir learned from the labels and from the teacher. Kabir-Base is the same model without a teacher. Only this comparison can show if distillation helped."

Then read the answer from the page, good or bad:

> <!--NM:rq2-short-->Kabir reaches a test PR-AUC of 0.714 (standard deviation 0.011), Kabir-Base 0.703 (standard deviation 0.010). The gain is 0.011, about as large as the spread over the seeds, and Kabir is higher for 2 of 3 seeds. This is a small gain on this data, not a proven one.<!--/NM-->

### 2:30 A fact changes

**Do:** change to the **demo window**. Point to the warning at the top.

**Say first:** "This part uses simple demo rules. The model that recognises a changed fact is not finished and tested yet. The memory engine behind it is real and tested."

1. Send `I live in Pune.`
2. Send `I have moved to Mumbai.` Point to **Replaces the old value**. The written answer to this message can sound odd, because it is made from the memories before the message was stored. Point only to the decision.
3. Send `Where do I live?` The memory used is the new one.
4. Open **Memory Timeline**. Show the two values with their dates. The old value has an end date.

**Say:** "Nothing was deleted. The old city is closed, and I can still ask about the past."

If you want to show a past date, first add both messages with different dates under **Memory Vault**, **Add a message**, in the field **When it was said**.

### 4:00 Undo

**Do:** open **Memory Vault**. Set **Status** to **Closed** and open the Pune memory. Show its history and reopen it.

**Say:** "Each automatic decision can be undone, because a model can be wrong."

### 4:40 The log

**Do:** return to the real application and open **Safety**. Run the check and read the result aloud.

**Say:** "Every change is in a log. Each entry holds the hash of the one before it, so a later edit is found."

**Close with:** "Finished are the distilled model for the keep decision and the versioned memory. The trained relation decision is the next step."

## If something goes wrong

| Problem | What to do |
|---|---|
| The page does not open | Read the terminal and start again with another port |
| "New messages cannot be checked" | The trained model is missing. Do not show the demo mode as the real system. Use the screenshots |
| The language model is not ready | Go on. The application quotes the closest memory and says so |
| An answer is slow | Wait up to 30 seconds, then show the screenshot |
| The check of the log fails | Read the reason aloud and do not hide it |
| The computer fails | Use the screenshots on another device or on paper |

**If you have only two minutes:** show 0:30 and 1:40.

## Likely questions during the demo

- **"Why did it keep this message?"** "The model gives a score but no reason. This is a limit of a classifier."
- **"Why does the real application not replace the old city?"** "That needs a second trained decision. The data method exists, but the model is not finished and tested yet. I did not want to hide simple rules behind the name of the model."
- **"Is one example proof?"** "No. The proof is the measured test on the Distillation page."
