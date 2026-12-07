# Changelog

Format: [Keep a Changelog](https://keepachangelog.com)
Versioning: [Semantic Versioning](https://semver.org)

## [Unreleased]

## [0.2.0] — 2026-12-06

**`recall` returns results in a different order when an `embedder` is given.**
Semantic similarity now counts toward the ranking (#4), as documented, where before
`impact_score` and `weight` alone decided it. Without an embedder, the order is
unchanged. **`recall` and `recall_async` now raise where they used to return
unranked results** (#8): when the embedder raises, and, for sync `recall`, inside
a running event loop. Code that relied on the silent fallback should catch the
error, or use `recall_async` in async code. **`glob_match` and `search_by_path`
match differently** (#5): `*` no longer crosses `/`, so a pattern that used one `*`
for "anything below" needs `**`, and `/**` now also matches the directory itself.
**`recall` now counts what it returns** (#6), so the usage penalty applies and
often-recalled nodes rank slightly lower than before.
Under the README's Compatibility rules, these changes make the next release a minor
(0.2.0).

### Removed

- **#7: the `[pgvector]` extra.** It installed `sqlalchemy`, `pgvector` and `numpy`,
  which nothing in the package imports: there is no SQL or pgvector backend.
  `pip install "nodus-memory[pgvector]"` now warns that the extra doesn't exist and
  installs the package without it, so no install breaks. `[openai]` stays.

### Fixed

- **#9: `InMemoryStore`'s docstring promised keyword search.** It said the store used
  "basic keyword search for `search_semantic`". `search_semantic` receives an
  embedding, never the query text, and with no stored embeddings returns nodes in
  insertion order, unranked. The docstring and README now say that. Keyword search
  would need the query text, which would mean changing the `MemoryStore` protocol, a
  breaking change for every backend.

- **#4: `recall()` and `recall_async()` ranked results without the query embedding.**
  Both called `score_nodes(candidates, query_tags=tags)`, so `semantic_score`, half the
  composite, was always 0. The embedding picked candidates but didn't rank them, and a
  node with a higher `impact_score` outranked an exact match. Both functions now share
  one helper, `_gather_and_rank`, that gathers candidates and passes the embedding to
  `score_nodes`. Infinity Claw calls `recall_async` without an embedder, so its results
  don't change.
- **#8: recall silently used a zero vector for the query embedding.** Sync `recall()`
  did so inside a running event loop, after any earlier `asyncio.run()` (where
  `asyncio.get_event_loop()` raised), and whenever the embedder raised; `recall_async()`
  did so when the embedder raised. A zero vector matches nothing, so callers got
  plausible but unranked results with no error. Now the embedder's error propagates,
  sync `recall()` raises `RuntimeError` inside a running loop and names `recall_async`,
  and an empty embedding list raises `ValueError`. Elsewhere, sync `recall()` runs the
  embedder on a private per-thread event loop, reused across calls, so a loop-bound
  client like `AsyncOpenAI` keeps working.
- **#5: `glob_match` didn't follow its documented segment rules.** A pattern without
  `**` went to `fnmatch.fnmatch`, where `*` matches `/`, so `/memory/u1/*` matched
  `/memory/u1/ent/upd/abc`. With `**`, `/memory/u1/**` became the regex `/memory/u1/.*`,
  which needs the trailing `/` and so didn't match `/memory/u1`. The two branches also
  disagreed about `*`. Now one translation handles every pattern: `*` and `?` stay
  within a segment, a whole-segment `**` matches zero or more segments, and any other
  `**` acts like `*` (the `.gitignore` rule). Two tests in `tests/test_memory.py`
  asserted the old behaviour and are corrected.
- **#6: `MemoryNode.usage_count` was never incremented**, so `usage_penalty` in scoring
  was always 0. `recall()` and `recall_async()` now add one for each node they return,
  after scoring. They call the store's `record_usage(node_ids, user_id)` when it has
  one; `InMemoryStore` does, under its lock. It is optional and not part of the
  `MemoryStore` protocol, so a backend without it (Infinity Claw's SQLite store) keeps
  working. Recall then increments the returned nodes in place, which that backend
  doesn't persist.

### Added

- **`py.typed`.** The package already had type hints, but without this marker mypy
  and other type checkers ignored them in an installed copy.
- **PyPI metadata.** Adds classifiers (Python 3.11–3.13, `Framework :: AsyncIO`,
  `Typing :: Typed`), keywords, and Changelog and Issues links. `license` is now the
  SPDX expression `"MIT"` rather than the deprecated `{ text = ... }` table.
- **README: "Compatibility".** Lists what Infinity Claw and other backends rely on
  (the exports and submodule paths, `MemoryNode`'s fields, the `MemoryStore`
  protocol, per-user isolation) and which changes break them.

## [0.1.0] — 2026-06-10

Published to [PyPI](https://pypi.org/project/nodus-memory/0.1.0/). No git tag was made.
This entry lists what the published wheel contains (the wheel is byte-identical to the one
in `dist/`, and its modules match the `nodus_memory/` tree from commit `6d3a241` onward).

An earlier version of this entry described the nodus-lang adapter that this repo held
before commits `813f164` and `6d3a241` (`MemoryStore` facade, `SQLAlchemyBackend`,
`attach_to_runtime`, `nd/index.nd`, a CLI). That adapter was never published; it is in
git history at `f02ab1e`.

### Added

- `MemoryNode` and `MemoryLink` dataclasses; `VALID_NODE_TYPES`, `VALID_MEMORY_TYPES`.
- Memory Address Space: `build_path()`, `parse_path()`, `glob_match()`,
  `derive_legacy_path()`; paths have the form `/memory/{tenant}/{namespace}/{type}/{id}`.
- Scoring: `MemoryScore`, `score_nodes()`, `update_feedback()` (mutates the node in place).
- Embedding: `EmbeddingProvider` protocol (async `embed()`), `NoopEmbeddingProvider`,
  `OpenAIEmbeddingProvider` (`openai` extra).
- Store: `MemoryStore` protocol and the thread-safe `InMemoryStore`.
- Retrieval: `recall()` and `recall_async()`.
- No required dependencies. A `pgvector` extra is declared but no code uses it.

[0.2.0]: https://github.com/Masterplanner25/nodus-memory/releases/tag/v0.2.0
[0.1.0]: https://pypi.org/project/nodus-memory/0.1.0/
