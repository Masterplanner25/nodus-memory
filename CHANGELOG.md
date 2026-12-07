# Changelog

Format: [Keep a Changelog](https://keepachangelog.com)
Versioning: [Semantic Versioning](https://semver.org)

## [Unreleased]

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

[0.1.0]: https://pypi.org/project/nodus-memory/0.1.0/
