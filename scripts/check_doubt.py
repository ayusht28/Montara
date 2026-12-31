"""How often does the local model notice that a newer message may have changed a fact? Our own small examples.

    python scripts/check_doubt.py     writes results/validation/chat_doubt.json

The examples were written after the prompt in memory/reader.py, but they also helped to choose between two
prompts. They are few and made up, so the result is only a first impression.
"""

from __future__ import annotations

import random

from montara.memory import LocalLLM
from montara.memory.reader import may_change
from montara.models.common import now_iso, project_root, write_json

CHANGES = [
    ("You are a nurse.", "they made me redundant"),
    ("You live in Kota.", "loving my new place in Udaipur"),
    ("Your favourite subject is maths.", "chemistry has won my heart"),
    ("You have a cat named Mimi.", "Mimi passed away on Sunday"),
    ("Your car is an Alto.", "sold it to a dealer"),
    ("You are married.", "the divorce came through"),
    ("Your appointment is on Friday.", "clinic called, they need another day"),
    ("You study law.", "switched to journalism this term"),
    ("You work at Wipro.", "my new office is at Accenture"),
    ("You do not eat eggs.", "had an omelette for breakfast, so good"),
    ("Your laptop is a Dell.", "my MacBook came today"),
    ("You live in Rewa.", "shifted all my things to Satna"),
    ("Your best friend is Aman.", "Aman and I don't talk anymore"),
    ("You play the guitar every evening.", "gave up music"),
    ("You are 21 years old.", "it's my birthday today!"),
]
ORDINARY = [
    ("You are a nurse.", "what a long day"),
    ("You live in Kota.", "my uncle visited us"),
    ("Your favourite subject is maths.", "the bus was late"),
    ("You have a cat named Mimi.", "Mimi is sleeping on my lap"),
    ("Your car is an Alto.", "traffic was terrible"),
    ("You are married.", "we had dinner outside"),
    ("Your appointment is on Friday.", "I feel hungry"),
    ("You study law.", "the library was full"),
    ("You work at Wipro.", "my team is nice"),
    ("You do not eat eggs.", "I made dal today"),
    ("Your laptop is a Dell.", "I watched cricket"),
    ("You live in Rewa.", "weekend trip to Satna was fun"),
    ("Your best friend is Aman.", "Aman is so funny"),
    ("You play the guitar every evening.", "learned a new song"),
    ("You are 21 years old.", "I need new shoes"),
]


def main() -> None:
    llm = LocalLLM(max_tokens=4)
    others = [(fact, said) for fact, _ in CHANGES for _, said in CHANGES if (fact, said) not in CHANGES]
    random.seed(0)
    sets = {"changes": CHANGES, "ordinary": ORDINARY, "change_of_another_fact": random.sample(others, 30)}
    report = {"kind": "validation", "created_at": now_iso(), "model": llm.name}
    for name, pairs in sets.items():
        rows = [{"fact": f, "message": m, "doubt": may_change(llm, f, m)} for f, m in pairs]
        report[name] = {"pairs": len(rows), "doubted": sum(r["doubt"] for r in rows), "rows": rows}
        print(name, report[name]["doubted"], "of", len(rows))
    write_json(project_root() / "results/validation/chat_doubt.json", report)


if __name__ == "__main__":
    main()
