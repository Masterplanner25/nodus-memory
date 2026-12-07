"""#5: in glob_match, * matches within one segment, and a ** segment matches
zero or more segments."""
import pytest

from nodus_memory import InMemoryStore, MemoryNode, glob_match

P = "/memory/u1/ent/upd/abc"


@pytest.mark.parametrize("path, pattern, expected", [
    # The issue's reproduction (main: True, False).
    (P, "/memory/u1/*", False),
    ("/memory/u1", "/memory/u1/**", True),
    # * is one segment.
    ("/memory/u1/ent", "/memory/u1/*", True),
    ("/memory/u1/ent/upd", "/memory/u1/*/upd", True),
    ("/memory/u1/ent/x/upd", "/memory/u1/*/upd", False),
    ("/memory/u1/entities", "/memory/u1/ent*", True),
    ("/memory/u1/ent/upd", "/memory/u1/ent*", False),
    ("/memory/u1/", "/memory/u1/*", True),       # * may be empty, as in fnmatch
    # ? is one character, never /.
    ("/memory/u1", "/memory/u?", True),
    ("/memory/u12", "/memory/u?", False),
    ("/memory/u/", "/memory/u?", False),
    # ** as a segment: zero or more segments.
    (P, "/memory/u1/**", True),
    (P, "/memory/**", True),
    (P, "/memory/u2/**", False),
    ("/memory/u1x", "/memory/u1/**", False),      # not a prefix match
    (P, "/memory/**/abc", True),
    ("/memory/abc", "/memory/**/abc", True),      # zero segments in the middle
    (P, "/memory/**/upd/*", True),
    (P, "/memory/**/ent", False),
    (P, "**", True),
    (P, "**/abc", True),
    ("abc", "**/abc", True),
    # ** inside a segment acts like *.
    ("/memory/u1/entities", "/memory/u1/ent**", True),
    ("/memory/u1/ent/upd", "/memory/u1/ent**", False),
    # Exact, and regex characters are literal.
    (P, P, True),
    (P, P + "x", False),
    ("/memory/a.b", "/memory/a.b", True),
    ("/memory/aXb", "/memory/a.b", False),
    ("/memory/a+b", "/memory/a+b", True),
])
def test_glob_match(path, pattern, expected):
    assert glob_match(path, pattern) is expected


def test_search_by_path_one_level():
    store = InMemoryStore()
    for path in ["/memory/u1/ent", "/memory/u1/ent/upd", "/memory/u1/ent/upd/abc"]:
        store.write(MemoryNode(content=path, user_id="u1", path=path))
    one = sorted(n.content for n in store.search_by_path("/memory/u1/ent/*", "u1", 10))
    deep = sorted(n.content for n in store.search_by_path("/memory/u1/ent/**", "u1", 10))
    # Through 0.1.0 the first also returned /memory/u1/ent/upd/abc, and the
    # second left out /memory/u1/ent itself.
    assert one == ["/memory/u1/ent/upd"]
    assert deep == ["/memory/u1/ent", "/memory/u1/ent/upd", "/memory/u1/ent/upd/abc"]
