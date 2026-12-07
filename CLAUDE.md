# nodus-memory — Claude instructions

## What this is, and where it sits

A Tier 2 agent-memory library: `MemoryNode`/`MemoryLink`, MAS path addressing
(`build_path()`, `parse_path()`, `glob_match()`), `score_nodes()`/`update_feedback()`,
`recall()`/`recall_async()`, the `EmbeddingProvider` protocol, and a thread-safe
`InMemoryStore`. Stdlib only at runtime; `openai` is an optional extra. Published to
**PyPI** as `nodus-memory`, module `nodus_memory`, flat layout, setuptools.

How it relates to Nodus (the language lives at `C:\dev\Coding Language`, repo
`Masterplanner25/Nodus`):

- It does **not** depend on `nodus-lang` and imports nothing from it, so it is **not
  a registered dependent**: nodus-lang's Gate 10a does not run this suite. It is
  tracked by the language repo's `tools/check_publish_drift.py`.
- It does not import `nodus-native-memory-engine` either. An earlier tree
  auto-detected the engine for hot paths (commit `27f95e2`); the current tree has no
  such code, whatever the engine's CHANGELOG says.
- `nodus-sdk` names it in its `memory` extra, but **nothing here is reachable from
  `.nd`**: nodus-sdk's `attach_memory()` takes nodus-lang's own `std:memory` store
  and refuses a `nodus_memory` store, a different product that shares a word
  (nodus-sdk #7). Do not describe this package as the store behind `std:memory`.
- Infinity Claw (`C:\dev\claw`) requires `nodus-memory>=0.1.0` and imports it in
  `claw/memory/`, so a breaking change here reaches that application.
- Its notes in the language repo are `docs/ecosystem/COMPANION_REPOS.md`
  § nodus-memory.

## Running and testing

```powershell
cd C:\dev\nodus-memory
"C:/dev/Coding Language/.venv/Scripts/python.exe" -m pytest -q
& "C:/dev/Coding Language/.venv/Scripts/python.exe" -m ruff check .
```

The language repo's `.venv` has this package installed editable and has
`pytest-asyncio` (the config sets `asyncio_mode = "auto"`). All tests are in
`tests/test_memory.py`. `ruff check .` is not clean today and is not a gate.

**CI** (`.github/workflows/ci.yml`, since 2026-12-06) has two jobs:
- **`test`**, the required status check on `main` (branches up to date, applied to
  admins). It runs pytest on Python 3.11, 3.12 and 3.13, the versions the classifiers
  list. It builds the wheel and sdist and runs `twine check`. Then it runs
  `.github/wheel_smoke.py` from `/tmp` against the installed wheel, which checks:
  - no runtime dependencies are declared, and `py.typed` and `LICENSE` ship;
  - claw's imports (root and `address` / `models` / `scoring`) resolve;
  - the README quick start: recall finds the node for its user and not for another.

  If the job is renamed, the protection rule has to change with it.
- **`dependents`**, not required. It clones `Masterplanner25/infinityclaw` (default
  branch `master`), installs it, then this checkout over it, and runs claw's memory
  tests: `test_phase5_milestone.py`, `test_phase6_milestone.py`, and
  `test_aindy_phase2/3/15.py`, deselecting `test_auth_endpoints` (it builds claw's
  gateway, which needs LLM credentials from claw's local `.env`). The one expected skip
  is the live-LLM test (`CLAW_LIVE_LLM`); any other skip fails the job. The step sets
  `pipefail`, because pytest is piped into `tee`: GitHub's default `bash -e` would
  otherwise pass the step with a failing test.

## The nodus-lang adapter is in git history only

This repo used to be a nodus-lang adapter (`attach_to_runtime`, `nm_*` host
functions, `import "nodus-memory"` from `.nd`). Commits `813f164` and `6d3a241`
replaced it with the current library. It is not on PyPI and not on `main`. Recover it
with:

```powershell
git show f02ab1e:src/nodus_memory/nodus_bindings.py
```

`docs/design/` still describes that adapter (04-language-bindings.md is its binding
design); each file now opens with a note saying so. A `pgvector` extra, also a
leftover (nothing imported `sqlalchemy`, `pgvector` or `numpy`), was removed after
0.1.0 (#7); `tests/test_extras.py` fails if an extra installs something nothing
imports. `.gitignore` ignores `src/`, where the
adapter lived, so anything restored there will not be committed.

## Rules

- **`MemoryStore` and `EmbeddingProvider` are protocols**: backends satisfy them by
  structure, not inheritance.
- **`update_feedback()` mutates the node in place.** Keep that; callers rely on it.
- **Keep the core stdlib-only.** Optional providers import lazily inside the function
  (see `OpenAIEmbeddingProvider` in `embedding.py`).

## Version: one place

`pyproject.toml` (`version =`). There is no `__version__` and no test pins the
version. `README.md` and `llms.txt` state it in prose.

## Release

1. `CHANGELOG.md` `[Unreleased]` → `[X.Y.Z] — date`; bump `pyproject.toml`.
2. Run the suite. PR to `main` and merge it.
3. From a clean tree, clear `dist/` (it holds the 0.1.0 build), then
   `python -m build` → `python -m twine check dist/*`.
4. `python -m twine upload dist/nodus_memory-X.Y.Z*` (account-scoped token in
   `~/.pypirc`). **Never write a token into any file in any repo.**
5. Tag `vX.Y.Z` and create the GitHub release **only after** the upload succeeds.
   0.1.0 was PyPI-only (no tag or release); 0.2.0 (2026-12-06) is the first tagged one.
6. `pip install nodus-memory==X.Y.Z` in a fresh venv to confirm. PyPI's JSON API and
   simple index lag for minutes after an upload; that is not a failed upload.

## Repo mechanics

- **Default branch is `main`**; it requires a PR. Branch, PR, the user merges.
- Commit with the `Co-Authored-By: Claude <model you are running> <noreply@anthropic.com>`
  trailer.
- A commit or PR body with `fix`/`close`/`resolve` before `#N` closes issue N on merge,
  even after "not". Only use them for issues the change resolves.
- `CHANGELOG.md` entries go in `[Unreleased]` in the same PR as the change.
- `Session Handoff Summary.md` at the root is gitignored: local notes on where work
  stopped, never committed.
