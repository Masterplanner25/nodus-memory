"""#8: recall never silently substitutes a zero vector for the query embedding."""
import asyncio
import threading

import pytest

from nodus_memory import InMemoryStore, MemoryNode, recall, recall_async


class FixedEmbedder:
    dimensions = 2

    async def embed(self, texts):
        return [[1.0, 0.0] for _ in texts]


class BrokenEmbedder:
    dimensions = 2

    async def embed(self, texts):
        raise RuntimeError("provider down")


class LoopBoundEmbedder:
    """Like AsyncOpenAI: remembers the loop of its first call and fails on any other."""
    dimensions = 2

    def __init__(self):
        self.loop = None

    async def embed(self, texts):
        loop = asyncio.get_running_loop()
        if self.loop is None:
            self.loop = loop
        elif loop is not self.loop:
            raise RuntimeError("client used from a different event loop")
        return [[1.0, 0.0] for _ in texts]


@pytest.fixture
def store():
    s = InMemoryStore()
    s.write(MemoryNode(content="first written", user_id="u1", embedding=[0.0, 1.0]))
    s.write(MemoryNode(content="exact match", user_id="u1", embedding=[1.0, 0.0]))
    return s


def test_sync_recall_propagates_an_embedder_error(store):
    # Through 0.1.0: ['first written', 'exact match'] and no error.
    with pytest.raises(RuntimeError, match="provider down"):
        recall("q", "u1", store, embedder=BrokenEmbedder(), limit=2)


def test_async_recall_propagates_an_embedder_error(store):
    with pytest.raises(RuntimeError, match="provider down"):
        asyncio.run(recall_async("q", "u1", store, embedder=BrokenEmbedder(), limit=2))


def test_sync_recall_inside_a_running_loop_raises_and_points_at_recall_async(store):
    async def inside():
        return recall("q", "u1", store, embedder=FixedEmbedder(), limit=1)

    # Through 0.1.0: returned ['first written'], the wrong node, silently.
    with pytest.raises(RuntimeError, match="recall_async"):
        asyncio.run(inside())


def test_sync_recall_without_an_embedder_works_inside_a_running_loop(store):
    async def inside():
        return recall("q", "u1", store, limit=5)

    assert len(asyncio.run(inside())) == 2


def test_sync_recall_works_after_asyncio_run(store):
    asyncio.run(asyncio.sleep(0))   # leaves no current event loop
    # Through 0.1.0 get_event_loop() raised here and a zero vector was used.
    assert [n.content for n in recall("q", "u1", store, embedder=FixedEmbedder(), limit=1)] == [
        "exact match"]


def test_sync_recall_reuses_one_loop_so_loop_bound_clients_keep_working(store):
    embedder = LoopBoundEmbedder()
    for _ in range(3):
        assert recall("q", "u1", store, embedder=embedder, limit=1)[0].content == "exact match"


def test_sync_recall_works_from_another_thread(store):
    out = []
    t = threading.Thread(target=lambda: out.append(
        recall("q", "u1", store, embedder=FixedEmbedder(), limit=1)[0].content))
    t.start()
    t.join(10)
    assert out == ["exact match"]


@pytest.mark.parametrize("mode", ["sync", "async"])
def test_an_empty_embedding_list_is_an_error(store, mode):
    class Empty:
        dimensions = 2

        async def embed(self, texts):
            return []

    with pytest.raises(ValueError, match="no embedding"):
        if mode == "sync":
            recall("q", "u1", store, embedder=Empty())
        else:
            asyncio.run(recall_async("q", "u1", store, embedder=Empty()))
