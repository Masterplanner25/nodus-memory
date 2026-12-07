"""Smoke-test the installed wheel. Run by CI from /tmp, so the checkout can't
shadow it.

Checks the wheel installs nothing at runtime (stdlib only), ships py.typed and
the license, exports what Infinity Claw imports, and that the README quick
start works: write a node, recall it for its user and not for another.
"""
import asyncio
import importlib.metadata
import importlib.resources
import sys

import nodus_memory
from nodus_memory import InMemoryStore, MemoryNode, build_path, recall, recall_async

assert "/tmp/wheel-venv/" in nodus_memory.__file__, nodus_memory.__file__
assert importlib.resources.files("nodus_memory").joinpath("py.typed").is_file(), "py.typed missing"
assert any(f.name == "LICENSE" for f in importlib.metadata.files("nodus-memory")), "LICENSE missing"
requires = [r for r in (importlib.metadata.requires("nodus-memory") or []) if "extra ==" not in r]
assert requires == [], f"runtime dependencies declared: {requires}"

# What Infinity Claw (claw/memory/) imports.
from nodus_memory.address import build_path as _bp  # noqa: E402,F401
from nodus_memory.models import VALID_MEMORY_TYPES, VALID_NODE_TYPES  # noqa: E402,F401
from nodus_memory.scoring import update_feedback  # noqa: E402,F401

store = InMemoryStore()
store.write(MemoryNode(
    content="The capital of France is Paris.",
    tags=["geography", "europe"],
    user_id="alice",
    path=build_path("smoke", "facts", "insight", "paris"),
))
assert [n.content for n in recall("France capital", "alice", store, tags=["geography"], limit=5)] == [
    "The capital of France is Paris."]
assert recall("France capital", "bob", store, tags=["geography"], limit=5) == []
assert len(asyncio.run(recall_async("France capital", "alice", store, tags=["geography"], limit=5))) == 1

print("ok", nodus_memory.__file__)
sys.exit(0)
