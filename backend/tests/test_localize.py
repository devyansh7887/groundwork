"""Pre-fix hunk alignment, scope ownership and bounded Python quotations."""

from collections import Counter

import pytest

from bench.localize import measure, owners, references
from evidence import check
from localize import refine
from retrieval import build_index, rank


def test_innermost_scope_excludes_module_class_and_decorator():
    src = b"""flag = True
class API:
    @staticmethod
    async def run():
        def nested():
            return 1
        return nested()
"""
    assert owners(src) == {4: 4, 5: 5, 6: 5, 7: 4}
    patch = """diff --git a/a.py b/a.py
@@ -6 +6 @@
-            return 1
+            return 2
"""
    scores = measure({"a.py": src}, patch, [["a.py", 3, 6]])
    assert scores["touched_functions"] == scores["lines_visible"] == 1
    assert scores["function_matches"] == 0


def test_insertion_only_has_no_prefixed_target():
    patch = "diff --git a/a.py b/a.py\n@@ -0,0 +1 @@\n+x = 1\n"
    assert references({}, patch) == set()


def test_relocate_only_unique_complete_hunks():
    patch = "diff --git a/a.py b/a.py\n@@ -1,2 +1 @@\n before\n-bug\n"
    raw = {"a.py": b"bug\nbefore\nbug\n"}
    shifts = Counter()
    assert references(raw, patch, align=False) == {("a.py", 2)}
    assert references(raw, patch, shifts=shifts) == {("a.py", 3)}
    assert shifts == {1: 1}
    with pytest.raises(ValueError, match="Ambiguous"):
        references({"a.py": raw["a.py"] * 2}, patch)
    with pytest.raises(ValueError, match="Wrong hunk length"):
        references(raw, patch.replace("1,2", "1,3"))


def example():
    src = (
        'class Client:\n    async def perform_action(self):\n        """\n'
        + "        Example\n" * 50
        + '        """\n        return 42\n\nother = 7\n'
    )
    files = {"api.py": src.replace("\n", "\r\n")}
    index = build_index(files)
    windows = rank(index, files, "Client.perform_action()", "hybrid")
    return files, index, windows


def test_body_excerpt_is_exact_bounded_and_does_not_claim_definition():
    files, index, windows = example()
    assert windows[0]["symbol"] == "Client.perform_action"
    [new] = refine(files, index, windows)
    assert new["quote"] == "        return 42"
    assert new["start"] == new["end"] == 55
    assert new["symbol"] == ""
    sha = "c" * 40
    assert (
        check(files, index, sha, dict(new, sha=sha, kind="excerpt"))["status"]
        == "observed"
    )
    assert "return 42" not in windows[0]["quote"]


def test_preserve_trace_ambiguous_definition_and_stale_input():
    files, index, windows = example()
    trace = rank(
        index, files, 'File "/src/api.py", line 3, in perform_action', "hybrid"
    )
    assert trace[0]["start"] <= 3 <= trace[0]["end"]
    assert refine(files, index, trace) == trace
    assert refine({"api.py": files["api.py"] + "# stale"}, index, windows) == windows
    index["nodes"] *= 2
    assert refine(files, index, windows) == windows
