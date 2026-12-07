# Contributing to nodus-memory

## Note on history

An earlier version of this repo provided nodus-lang bindings
(`attach_to_runtime`, `.nd` script import). The current package is the
standalone Tier 2 memory library. The old adapter is in git history.

## Setup

```bash
git clone https://github.com/Masterplanner25/nodus-memory.git
cd nodus-memory
pip install -e ".[dev]"
```

## Running tests

```bash
pytest tests/ -q
```

## Code style

- Python 3.11+
- No required external dependencies (stdlib only); optional providers import
  lazily inside the function that needs them (see `OpenAIEmbeddingProvider`)
- `MemoryStore` and `EmbeddingProvider` are protocols — backends satisfy
  them by structure, not inheritance
- `update_feedback` mutates the node in-place — keep this invariant
- The package does not import `nodus-native-memory-engine`; an earlier tree
  auto-detected it for hot-path scoring, but the current code has no such path

## Changing the API or behaviour

Infinity Claw persists `MemoryNode`'s fields and implements the `MemoryStore`
protocol in its own SQLite backend. Read [Compatibility](README.md#compatibility)
in the README before changing either, an import path, or how `recall`,
`build_path` or `glob_match` behave. In the PR, say what existing callers and
backends will see.

## Submitting changes

`main` is protected. Every change goes through a pull request, including the
maintainer's.

1. Fork the repo, or create a branch from `main`.
2. Add tests for any new behaviour.
3. Add an entry under `## [Unreleased]` in `CHANGELOG.md`, in the same PR.
4. Open a pull request saying what changes and why.
5. CI (`.github/workflows/ci.yml`) runs two jobs:
   - **`test`**:
     - pytest on Python 3.11, 3.12 and 3.13;
     - builds the wheel and sdist and checks them with `twine check`;
     - installs the wheel and runs the README quick start against it
       (`.github/wheel_smoke.py`).
   - **`dependents`**: Infinity Claw's memory tests against your branch.

   The PR can merge only when `test` passes and the branch is up to date with
   `main`. Use "Update branch" on the PR if it falls behind. `dependents` isn't
   required, but a failure there means claw would break.
