"""#9: InMemoryStore.search_semantic does what its docstring says: cosine
ranking, and with no embeddings, insertion order (no keyword search)."""
from nodus_memory import InMemoryStore, MemoryNode


def test_without_embeddings_nodes_come_back_in_insertion_order_unranked():
    store = InMemoryStore()
    for text in ["the weather is sunny", "deploy failed: database timeout", "lunch at noon"]:
        store.write(MemoryNode(content=text, user_id="u1"))
    got = [n.content for n in store.search_semantic([1.0, 0.0], "u1", 3)]
    assert got == ["the weather is sunny", "deploy failed: database timeout", "lunch at noon"]


def test_with_embeddings_highest_cosine_first_and_missing_embedding_scores_zero():
    store = InMemoryStore()
    store.write(MemoryNode(content="none", user_id="u1"))
    store.write(MemoryNode(content="far", user_id="u1", embedding=[0.0, 1.0]))
    store.write(MemoryNode(content="near", user_id="u1", embedding=[0.9, 0.1]))
    got = [n.content for n in store.search_semantic([1.0, 0.0], "u1", 3)]
    assert got[0] == "near" and set(got[1:]) == {"far", "none"}


def test_the_docstring_no_longer_promises_keyword_search():
    doc = " ".join(InMemoryStore.__doc__.split())
    assert "basic keyword search" not in doc   # the 0.1.0 wording (#9)
    assert "no keyword search" in doc and "insertion order" in doc
