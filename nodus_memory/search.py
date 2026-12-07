"""High-level memory retrieval functions."""
from __future__ import annotations

import asyncio
import threading
from typing import Optional

from .embedding import EmbeddingProvider, NoopEmbeddingProvider
from .models import MemoryNode
from .scoring import score_nodes
from .store import MemoryStore


_thread_state = threading.local()


def _sync_loop() -> asyncio.AbstractEventLoop:
    """A private event loop for sync :func:`recall`, one per thread, reused.

    Reused so an embedder that keeps an async client (``AsyncOpenAI``, whose
    connections belong to the loop that opened them) works on every call, not
    only the first. Private so it neither needs nor changes the thread's
    current loop. Through 0.1.0 recall used ``asyncio.get_event_loop()``,
    which raises after any earlier ``asyncio.run()``; that error was caught
    and replaced by a zero vector (#8).
    """
    loop = getattr(_thread_state, "loop", None)
    if loop is None or loop.is_closed():
        loop = asyncio.new_event_loop()
        _thread_state.loop = loop
    return loop


def _check_embedding(embeddings: list[list[float]]) -> list[float]:
    if not embeddings:
        raise ValueError("the embedder returned no embedding for the query")
    return embeddings[0]


def _gather_and_rank(
    user_id: str,
    store: MemoryStore,
    *,
    embedding: Optional[list[float]],
    limit: int,
    tags: Optional[list[str]],
) -> list[MemoryNode]:
    """The part of recall shared by :func:`recall` and :func:`recall_async`:
    gather candidates, then rank them by composite score.

    *embedding* is the query's embedding, or ``None`` when there is no
    embedder or no query. It picks semantic candidates **and** feeds the
    semantic half of the score. Through 0.1.0 it did only the first: both
    functions called ``score_nodes`` without it, so ``semantic_score`` was
    always 0 and any node with a higher impact or weight outranked an exact
    semantic match (#4). One helper, so the two can't drift apart again.
    """
    candidates: list[MemoryNode] = []

    if tags:
        candidates = store.search_by_tags(tags, user_id, limit * 3)

    if embedding is not None:
        semantic = store.search_semantic(embedding, user_id, limit * 3)
        seen = {n.id for n in candidates}
        candidates.extend(n for n in semantic if n.id not in seen)
    elif not candidates:
        candidates = store.list_by_user(user_id, limit * 3)

    if not candidates:
        return []

    scored = score_nodes(candidates, query_tags=tags, query_embedding=embedding)
    results = [node for node, _ in scored[:limit]]
    _record_usage(store, results, user_id)
    return results


def _record_usage(store: MemoryStore, nodes: list[MemoryNode], user_id: str) -> None:
    """Count one use of each node *nodes* returned, after scoring, so a recall
    doesn't penalise its own results.

    A store that persists the count offers an optional
    ``record_usage(node_ids, user_id)``; it isn't part of the ``MemoryStore``
    protocol, so a backend without it keeps working. Without it, the returned
    node objects are incremented in place, as ``update_feedback`` mutates in
    place. Through 0.1.0 nothing incremented ``usage_count``, so the usage
    penalty in scoring was always 0 (#6).
    """
    if not nodes:
        return
    hook = getattr(store, "record_usage", None)
    if hook is not None:
        hook([n.id for n in nodes], user_id)
    else:
        for node in nodes:
            node.usage_count += 1


def recall(
    query: str,
    user_id: str,
    store: MemoryStore,
    *,
    embedder: Optional[EmbeddingProvider] = None,
    limit: int = 5,
    tags: Optional[list[str]] = None,
) -> list[MemoryNode]:
    """Recall the most relevant memory nodes for *query*.

    Strategy:
    1. If *tags* provided: tag search (fast, no embedding needed)
    2. If embedder available: semantic search with embedding
    3. Combine and re-rank by composite score

    Args:
        query:    Natural language query string.
        user_id:  Tenant ID for isolation.
        store:    Memory store backend.
        embedder: Optional embedding provider.
        limit:    Maximum nodes to return.
        tags:     Optional tag filter applied before semantic search.

    Returns:
        Up to *limit* nodes sorted by composite relevance score.

    Raises:
        RuntimeError: When called inside a running event loop with an
            *embedder*; use :func:`recall_async` there.
        Exception:    Whatever the embedder raises.
    """
    embedding: Optional[list[float]] = None
    if embedder is not None and query:
        # Through 0.1.0 both of these fell back to a zero vector, which matches
        # nothing, and returned plausible but unranked results with no error
        # (#8). Now a running loop raises, and an embedder's error propagates.
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            pass
        else:
            raise RuntimeError(
                "recall() can't await the embedder inside a running event loop; "
                "use 'await recall_async(...)' instead"
            )
        embedding = _check_embedding(_sync_loop().run_until_complete(embedder.embed([query])))

    return _gather_and_rank(user_id, store, embedding=embedding, limit=limit, tags=tags)


async def recall_async(
    query: str,
    user_id: str,
    store: MemoryStore,
    *,
    embedder: Optional[EmbeddingProvider] = None,
    limit: int = 5,
    tags: Optional[list[str]] = None,
) -> list[MemoryNode]:
    """Async version of :func:`recall` — preferred in async contexts.

    An exception from the embedder propagates.
    """
    embedding: Optional[list[float]] = None
    if embedder is not None and query:
        # An embedder's error propagates; through 0.1.0 it became a zero vector (#8).
        embedding = _check_embedding(await embedder.embed([query]))

    return _gather_and_rank(user_id, store, embedding=embedding, limit=limit, tags=tags)
