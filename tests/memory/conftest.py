import hashlib
import re
from types import SimpleNamespace

import numpy as np
import pytest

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


@pytest.fixture
def make_engine():
    engines = []

    def make(path=":memory:", **settings):
        engines.append(MemoryEngine(path, WordGate(), WordEmbedder(), EngineSettings(**settings)))
        return engines[-1]

    yield make
    for engine in engines:
        engine.close()


@pytest.fixture
def engine(make_engine):
    return make_engine()
