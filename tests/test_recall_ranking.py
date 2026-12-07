"""#4: recall and recall_async rank with the query embedding, so semantic
similarity carries its half of the composite score."""
import asyncio

import pytest

from nodus_memory import InMemoryStore, MemoryNode, recall, recall_async


class FixedEmbedder:
    dimensions = 2

    def __init__(self, vector=(1.0, 0.0)):
        self.vector = list(vector)

    async def embed(self, texts):
        return [list(self.vector) for _ in texts]


def _run(mode, *args, **kwargs):
    if mode == "sync":
        # Sync recall gets the embedding with asyncio.get_event_loop(), which
        # raises after any earlier asyncio.run() and falls back to a zero
        # vector (#8). Give it a current loop so these tests measure ranking
        # (#4) alone.
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return recall(*args, **kwargs)
        finally:
            asyncio.set_event_loop(None)
            loop.close()
    return asyncio.run(recall_async(*args, **kwargs))


@pytest.fixture
def store():
    s = InMemoryStore()
    s.write(MemoryNode(content="exact match", user_id="u1", embedding=[1.0, 0.0]))
    s.write(MemoryNode(content="orthogonal", user_id="u1", embedding=[0.0, 1.0], impact_score=0.5))
    return s


@pytest.mark.parametrize("mode", ["sync", "async"])
def test_the_semantic_match_ranks_first(store, mode):
    got = [n.content for n in _run(mode, "q", "u1", store, embedder=FixedEmbedder(), limit=2)]
    # Through 0.1.0: ['orthogonal', 'exact match'], ranked by impact alone.
    assert got == ["exact match", "orthogonal"]


@pytest.mark.parametrize("mode", ["sync", "async"])
def test_the_query_embedding_decides_the_order(store, mode):
    got = [n.content for n in _run(mode, "q", "u1", store, embedder=FixedEmbedder((0.0, 1.0)), limit=2)]
    assert got == ["orthogonal", "exact match"]


@pytest.mark.parametrize("mode", ["sync", "async"])
def test_tag_candidates_are_ranked_by_similarity_too(mode):
    s = InMemoryStore()
    s.write(MemoryNode(content="near", user_id="u1", tags=["t"], embedding=[0.9, 0.1]))
    s.write(MemoryNode(content="far", user_id="u1", tags=["t"], embedding=[0.1, 0.9], weight=1.5))
    got = [n.content for n in _run(mode, "q", "u1", s, embedder=FixedEmbedder(), tags=["t"], limit=2)]
    assert got == ["near", "far"]


@pytest.mark.parametrize("mode", ["sync", "async"])
def test_without_an_embedder_ranking_is_unchanged(store, mode):
    # No query embedding: impact and weight decide, as before.
    got = [n.content for n in _run(mode, "q", "u1", store, limit=2)]
    assert got == ["orthogonal", "exact match"]
