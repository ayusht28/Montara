import pytest
from memory_fakes import WordEmbedder, WordGate

from smritikavach.memory import EngineSettings, MemoryEngine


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
