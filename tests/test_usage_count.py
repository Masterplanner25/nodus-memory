"""#6: recall counts each node it returns in usage_count, so the usage
penalty in scoring can apply."""
import asyncio

import pytest

from nodus_memory import InMemoryStore, MemoryNode, recall, recall_async


def _run(mode, *args, **kwargs):
    if mode == "sync":
        return recall(*args, **kwargs)
    return asyncio.run(recall_async(*args, **kwargs))


@pytest.mark.parametrize("mode", ["sync", "async"])
def test_three_recalls_count_three(mode):
    store = InMemoryStore()
    n = store.write(MemoryNode(content="a", user_id="u1", tags=["t"]))
    for _ in range(3):
        _run(mode, "q", "u1", store, tags=["t"])
    # Through 0.1.0: 0.
    assert store.get(n.id, "u1").usage_count == 3


def test_only_returned_nodes_are_counted():
    store = InMemoryStore()
    hi = store.write(MemoryNode(content="hi", user_id="u1", tags=["t"], impact_score=0.9))
    lo = store.write(MemoryNode(content="lo", user_id="u1", tags=["t"]))
    assert [n.content for n in recall("q", "u1", store, tags=["t"], limit=1)] == ["hi"]
    assert (hi.usage_count, lo.usage_count) == (1, 0)


def test_counting_happens_after_scoring():
    # The returned node shows its count, but this call's ranking used the old one.
    store = InMemoryStore()
    n = store.write(MemoryNode(content="a", user_id="u1", tags=["t"]))
    (got,) = recall("q", "u1", store, tags=["t"])
    assert got is n and got.usage_count == 1


def test_the_usage_penalty_now_applies():
    store = InMemoryStore()
    a = store.write(MemoryNode(content="a", user_id="u1", tags=["t"]))
    b = store.write(MemoryNode(content="b", user_id="u1", tags=["t"]))
    first = recall("q", "u1", store, tags=["t"], limit=1)[0]
    # The other node is now less used, so it ranks first next time.
    second = recall("q", "u1", store, tags=["t"], limit=1)[0]
    assert {first.content, second.content} == {"a", "b"}
    assert (a.usage_count, b.usage_count) == (1, 1)


def test_other_users_nodes_are_not_counted_by_the_hook():
    store = InMemoryStore()
    n = store.write(MemoryNode(content="a", user_id="u1"))
    store.record_usage([n.id], "u2")
    assert n.usage_count == 0


class CopyingStore(InMemoryStore):
    """Like a persisting backend: returns copies, so in-place changes are lost."""

    def _copy(self, nodes):
        import copy
        return [copy.copy(n) for n in nodes]

    def search_by_tags(self, *a):
        return self._copy(super().search_by_tags(*a))


def test_a_store_with_the_hook_persists_the_count():
    store = CopyingStore()
    n = store.write(MemoryNode(content="a", user_id="u1", tags=["t"]))
    recall("q", "u1", store, tags=["t"])
    recall("q", "u1", store, tags=["t"])
    assert n.usage_count == 2


def test_a_store_without_the_hook_still_works_and_counts_the_returned_nodes():
    class NoHook(CopyingStore):
        record_usage = None   # as if the backend didn't define it

    store = NoHook()
    n = store.write(MemoryNode(content="a", user_id="u1", tags=["t"]))
    (got,) = recall("q", "u1", store, tags=["t"])
    assert got.usage_count == 1      # the caller's copy
    assert n.usage_count == 0        # nothing persisted: the store has no hook
