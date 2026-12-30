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
    engine = MemoryEngine(path, WordGate(), WordEmbedder(), EngineSettings())
    while True:  # the test kills this process
        engine.delete(engine.ingest("I like tea").id)
        engine.release(engine.ingest("evil plan").id)


def write_some(path, ready, start):
    ready.release()
    if not start.wait(60):
        raise TimeoutError("the test never gave the start signal")
    engine = MemoryEngine(path, WordGate(), WordEmbedder(), EngineSettings())
    for number in range(25):
        engine.ingest(f"tea number {number}")
    engine.close()
