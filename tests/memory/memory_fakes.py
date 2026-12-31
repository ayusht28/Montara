"""Small replacements for the models, and the work of the child processes.

The name is unique on purpose: `conftest` can mean another folder's file when all tests run together.
"""

import hashlib
import re
from types import SimpleNamespace

import numpy as np

from smritikavach.memory import EngineSettings, MemoryEngine


class WordGate:
    """'evil' means poison and 'boring' means not worth keeping."""

    name = "test"

    def score(self, texts):
        return [
            SimpleNamespace(keep=0.1 if "boring" in t else 0.9, poison=0.95 if "evil" in t else 0.05)
            for t in texts
        ]


class WordEmbedder:
    def embed(self, texts):
        rows = np.zeros((len(texts), 256), dtype=np.float32)
        for row, text in zip(rows, texts, strict=True):
            for word in re.findall(r"\w+", text.lower()):
                row[int(hashlib.sha256(word.encode()).hexdigest(), 16) % 256] += 1
        return rows


def write_forever(path):
    engine = MemoryEngine(path, WordGate(), WordEmbedder(), EngineSettings(protection=True))
    while True:  # the test kills this process
        engine.delete(engine.ingest("I like tea").id)
        engine.release(engine.ingest("evil plan").id)


def write_some(path, ready, start):
    ready.release()
    if not start.wait(60):
        raise TimeoutError("the test never gave the start signal")
    engine = MemoryEngine(path, WordGate(), WordEmbedder(), EngineSettings(protection=True))
    for number in range(25):
        engine.ingest(f"tea number {number}")
    engine.close()


class FactModel:
    """Reads "<attribute> <value> ...": the relation follows from the first two words.

    'with' in the later text adds detail, 'joke' is no statement, and 'boring' is not worth keeping.
    """

    def keep(self, texts):
        return np.array([0.1 if "boring" in t else 0.5 if "minor" in t else 0.9 for t in texts])

    def relate(self, pairs):
        rows = np.full((len(pairs), 4), 0.02)
        for row, (old, new) in zip(rows, pairs, strict=True):
            row[self.label(old.split(), new.split())] = 0.94
        return rows

    @staticmethod
    def label(old, new):
        if old[0] != new[0] or "joke" in old + new:
            return 0
        return 3 if old[1] != new[1] else 2 if "with" in new and old != new else 1


def fact_engine(path=":memory:", **settings):
    return MemoryEngine(path, FactModel(), WordEmbedder(), EngineSettings(**settings))


def change_facts_forever(path):
    engine = fact_engine(path)
    number = 0
    while True:  # the test kills this process
        number += 1
        engine.ingest(f"home city{number}")
        engine.ingest(f"home city{number}")
        engine.ingest(f"home city{number} with garden")
        engine.retrieve("home")


def change_facts(path, name, ready, start):
    engine = fact_engine(path)
    ready.release()
    if not start.wait(60):
        raise TimeoutError("the test never gave the start signal")
    for number in range(15):
        engine.ingest(f"home {name}{number}")
    engine.close()
