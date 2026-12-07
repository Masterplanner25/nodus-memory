# nodus-memory

**Persistent, searchable, scored agent memory for Nodus AI systems.**

Provides typed memory nodes with MAS (Memory Address Space) hierarchical path
addressing, tag + semantic + impact scoring, an embedding-provider protocol, and
sync/async recall. No required external dependencies: the in-memory store and the
no-op embedder work out of the box.

> **Note:** An earlier version of this repo provided nodus-lang bindings
> (`attach_to_runtime`, `import "nodus-memory"` in `.nd` scripts). That
> implementation is preserved in the git history only; it was never published.
> The current package is a standalone Python library. It does not depend on
> `nodus-lang`, and nothing in it is reachable from `.nd` code.

> **Status:** v0.1.0, published on [PyPI](https://pypi.org/project/nodus-memory/).

---

## Install

```bash
pip install nodus-memory

# With OpenAI embeddings:
pip install "nodus-memory[openai]"
```

`[openai]` is the only extra. There is no SQL or pgvector backend: `InMemoryStore`
is the only store shipped, and any class satisfying `MemoryStore` can be used
instead. Through 0.1.0 a `[pgvector]` extra installed `sqlalchemy`, `pgvector` and
`numpy` although nothing used them (#7). Asking pip for it now prints a warning
that the extra doesn't exist and installs the package without it.

---

## What it provides

| Component | Purpose |
|---|---|
| `MemoryNode` | Content node with tags, path, embedding, scores, feedback counters |
| `MemoryLink` | Directed causal/associative link between nodes (a data record; no store method uses it) |
| `build_path` / `parse_path` / `glob_match` / `derive_legacy_path` | MAS hierarchical addressing |
| `score_nodes` / `update_feedback` / `MemoryScore` | Composite relevance scoring |
| `EmbeddingProvider` / `NoopEmbeddingProvider` / `OpenAIEmbeddingProvider` | Async embedding protocol + implementations |
| `MemoryStore` / `InMemoryStore` | Store protocol + thread-safe in-process store (dev + tests) |
| `recall` / `recall_async` | Sync and async retrieval with optional embedder |

---

## Quick start

```python
from nodus_memory import MemoryNode, InMemoryStore, recall

store = InMemoryStore()

node = MemoryNode(
    content="The capital of France is Paris.",
    tags=["geography", "europe"],
    user_id="alice",
    path="/memory/alice/facts/geography/paris-capital",
)
store.write(node)

results = recall("France capital", "alice", store, tags=["geography"], limit=5)
for n in results:
    print(n.content)
```

Output:

```
The capital of France is Paris.
```

Every store method and both recall functions take a `user_id`; nodes are only
returned to the `user_id` they were written with.

---

## MemoryNode

```python
from nodus_memory import MemoryNode, VALID_NODE_TYPES, VALID_MEMORY_TYPES

node = MemoryNode(
    content="Important fact",
    tags=["fact", "geography"],
    user_id="alice",                              # tenant/owner
    path="/memory/alice/facts/geography/paris",   # optional MAS path
    node_type="insight",                          # see VALID_NODE_TYPES
    memory_type="insight",                        # see VALID_MEMORY_TYPES
    embedding=[0.1, 0.2, 0.3],                    # optional float list
)
node.id            # UUID str (auto-generated)
node.created_at    # datetime, UTC
node.weight        # float, starts at 1.0; feedback keeps it within 0.1-2.0
node.impact_score  # float, starts at 0.0; feedback sets it to success / total
```

`VALID_NODE_TYPES` is `{"decision", "outcome", "insight", "relationship", "execution"}`
and `VALID_MEMORY_TYPES` is `{"decision", "outcome", "failure", "insight"}`. They are
published for callers to check against; `MemoryNode` itself does not validate either
field.

---

## MAS path addressing

```python
from nodus_memory import build_path, parse_path, glob_match

path = build_path("alice", "work", "fact", "paris")
print(path)
print(parse_path(path))

print(glob_match("/memory/alice/work/fact/paris", "/memory/alice/work/**"))
print(glob_match("/memory/alice/work/fact/paris", "/memory/alice/home/**"))
```

Output:

```
/memory/alice/work/fact/paris
{'root': '/memory', 'tenant_id': 'alice', 'namespace': 'work', 'addr_type': 'fact', 'node_id': 'paris'}
True
False
```

`build_path(tenant_id, namespace, addr_type, node_id=None)` always prefixes `/memory`.
`parse_path()` returns `{}` for a path that does not start with `/memory`.

In `glob_match` (and so `InMemoryStore.search_by_path`):

| Pattern part | Matches |
|---|---|
| `*` | Any characters within one segment, never `/` |
| `?` | One character within a segment |
| `**` as a whole segment | Zero or more segments: `/memory/u1/**` matches `/memory/u1` and everything below it |
| `**` inside a segment (`a**b`) | The same as `*`, as in `.gitignore` |

Everything else matches literally. So `/memory/u1/*` matches `/memory/u1/ent` but
not `/memory/u1/ent/upd`. Through 0.1.0, a pattern without `**` went to `fnmatch`,
where one `*` matched any depth, and `/**` didn't match zero segments (#5).

---

## Scoring and feedback

```python
from nodus_memory import score_nodes, update_feedback

nodes = store.list_by_user("alice")
scored = score_nodes(nodes, query_embedding=[0.1, 0.2, 0.3], query_tags=["geography"])

for n, score in scored:
    print(n.content, round(score.total, 3))
    # score.semantic_score, .tag_score, .impact_score, .weight, .usage_penalty

# Record an outcome to adjust future scores (mutates the node in place)
update_feedback(node, success=True)    # weight x1.05 (cap 2.0), impact = successes / total
update_feedback(node, success=False)   # weight x0.95 (floor 0.1), impact recomputed
```

`score_nodes()` returns a list of `(node, MemoryScore)` tuples sorted by
`score.total` descending, where
`total = 0.5*semantic + 0.2*tag + 0.2*impact + 0.1*weight - 0.05*usage_penalty`.
`InMemoryStore.update_feedback(node_id, success)` does the same by id.

`usage_penalty` is a node's `usage_count` divided by the highest among the
candidates. **`recall()` and `recall_async()` add one to `usage_count` for each
node they return**, after scoring. A store that persists the count offers an
optional `record_usage(node_ids, user_id)` method, and recall calls it;
`InMemoryStore` has one. A store without it still works, and recall then
increments the returned nodes in place, which isn't persisted. Through 0.1.0
nothing incremented `usage_count`, so the penalty was always 0 (#6).

---

## Embedding

`EmbeddingProvider` is a protocol with an **async** `embed()` and a `dimensions`
property.

```python
from nodus_memory import EmbeddingProvider, NoopEmbeddingProvider

# Zero-vector fallback: no embedding dependency needed
embedder = NoopEmbeddingProvider()          # dimensions=1536 by default

# Custom embedder: satisfy the protocol by structure
class MyEmbedder:
    dimensions = 3
    async def embed(self, texts: list[str]) -> list[list[float]]:
        return [[float(len(t)), 0.0, 1.0] for t in texts]

print(isinstance(MyEmbedder(), EmbeddingProvider))
```

Output:

```
True
```

With the `openai` extra installed:

```python
from nodus_memory import OpenAIEmbeddingProvider

embedder = OpenAIEmbeddingProvider(api_key="sk-...", model="text-embedding-3-small")
```

`OpenAIEmbeddingProvider` raises `ImportError` at construction if `openai` is not
installed.

---

## Recall

```python
import asyncio
from nodus_memory import recall, recall_async

# Sync: recall(query, user_id, store, *, embedder=None, limit=5, tags=None)
results = recall(
    "capital of France",
    "alice",
    store,
    embedder=MyEmbedder(),   # optional
    tags=["geography"],      # optional tag filter
    limit=10,
)

# Async
results = asyncio.run(recall_async("capital of France", "alice", store, embedder=MyEmbedder()))
```

Both return a list of `MemoryNode`. Candidates come from a tag search (when `tags`
is given) plus a semantic search on the store (when `embedder` is given), or else
the user's most recent nodes. `InMemoryStore.search_semantic` ranks by cosine
similarity to the query embedding; when none of the user's nodes has an
embedding, it returns nodes in insertion order, unranked, since it receives an
embedding and never the query text (it does no keyword search). The candidates
are then ranked by `score_nodes()`
with the query tags and the query embedding, so cosine similarity carries half
the composite score. Through 0.1.0 the embedding only selected candidates and
`semantic_score` was always 0, so a node with a higher `impact_score` or
`weight` outranked an exact semantic match (#4).

**Errors are raised, not hidden.** An exception from the embedder propagates out
of `recall()` and `recall_async()`. The sync `recall()` can't await an embedder
from inside a running event loop, so there it raises `RuntimeError` pointing at
`recall_async()`; use that in async code. Elsewhere it runs the embedder on a
private event loop, one per thread and reused, so it works after an earlier
`asyncio.run()` and with a client such as `AsyncOpenAI` across calls. Through
0.1.0 each of these cases silently used a zero vector, which matches nothing, and
returned unranked results (#8).

---

## Compatibility

Infinity Claw builds its agent memory on this package. Code depends on it in
four places:
- **The exports.** Claw imports `MemoryNode`, `InMemoryStore` and `recall_async`
  from the root, and `build_path`, `VALID_NODE_TYPES`, `VALID_MEMORY_TYPES` and
  `update_feedback` from `nodus_memory.address`, `.models` and `.scoring`. Those
  submodule paths are API too.
- **`MemoryNode`'s fields.** A backend persists them; claw's SQLite store writes
  every field to a column and reads it back.
- **The `MemoryStore` protocol.** A backend satisfies it by structure, so adding a
  method to the protocol, or changing a signature, breaks backends that don't
  have it. `record_usage` is used when present and is not part of the protocol.
- **Behaviour callers rely on:** `update_feedback()` mutates the node in place,
  and nodes are returned only to the `user_id` they were written with.

CI's `dependents` job runs claw's memory tests against every change here.

**What counts as breaking:**

| Change | Effect on existing code | Kind |
|---|---|---|
| An export, or a submodule path above, removed or renamed | Imports fail | Breaking |
| A `MemoryNode` field removed, renamed or retyped | Backends and callers break | Breaking |
| A method added to `MemoryStore`, or a signature changed | Existing backends no longer satisfy it | Breaking |
| `build_path`'s format or `glob_match`'s matching changes | Stored paths or patterns match differently | Breaking (behaviour) |
| `recall` ranks or filters differently | Different memories come back | Breaking (behaviour) |
| A new `MemoryNode` field with a default | None for callers; a persisting backend ignores it until it adds a column | Compatible |
| A new optional keyword or function | None | Compatible |

Before 1.0, a compatible change takes a patch release and a breaking change a
minor release (0.x → 0.x+1). A breaking change's CHANGELOG entry opens by saying
what breaks.

---

## Design

- **No required dependencies.** Core models, MAS, scoring, and the in-memory store
  are pure stdlib. `openai` is an optional extra, imported lazily.
- **Protocol-based store.** Any class satisfying `MemoryStore` (`write`, `get`,
  `search_by_tags`, `search_by_path`, `search_semantic`, `update_feedback`,
  `delete`, `list_by_user`) works as a backend.
- **Thread-safe.** `InMemoryStore` guards its dict with a `threading.Lock`.

---

## Development

```bash
pip install -e ".[dev]"
pytest tests/ -q
```

---

## License

MIT — see [LICENSE](LICENSE).
