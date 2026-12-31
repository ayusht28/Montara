import pytest
from memory_fakes import WordEmbedder, WordGate

from smritikavach.memory import EngineSettings, MemoryEngine


@pytest.fixture
def make_engine():
    """Engines of the earlier design: no relation decision, and the optional safety check is on."""
    engines = []

    def make(path=":memory:", gate=None, **settings):
        chosen = EngineSettings(**{"protection": True, **settings})
        engines.append(MemoryEngine(path, gate or WordGate(), WordEmbedder(), chosen))
        return engines[-1]

    yield make
    for engine in engines:
        engine.close()


@pytest.fixture
def engine(make_engine):
    return make_engine()
