"""Contract for the scoped map and three deterministic retrieval strategies."""

import json

import pytest

from retrieval import build_index, rank


def test_specific_targets_and_scope_resolution():
    index = build_index(
        {
            "src/lib/core.py": "def save(): return 1\n",
            "src/lib/client.py": """
from .core import save as persist
import lib.core as api
from . import core
class A:
    def save(self): return persist()
    def run(self): return self.save()
class B:
    def save(self): return core.save()
    def run(self): return self.save()
def factory():
    def save(): return api.save()
    return save()
def parameter(persist): return persist()
def unknown(): return mystery.save()
""",
        }
    )
    calls = {(c["caller"], c["callee"]): (c["target_file"], c["target"]) for c in index["calls"]}
    for caller, method in [("A.save", "persist"), ("B.save", "core.save"), ("factory.save", "api.save")]:
        assert calls[caller, method] == ("src/lib/core.py", "save")
    assert calls["A.run", "self.save"][1] == "A.save"
    assert calls["B.run", "self.save"][1] == "B.save"
    assert calls["factory", "save"][1] == "factory.save"
    assert calls["parameter", "persist"] == calls["unknown", "mystery.save"] == (None, None)
    assert index["unresolved"] == 2
    assert {edge["kind"] for edge in index["edges"]} == {"call", "import"}
    assert all(edge["target"] == "src/lib/core.py" for edge in index["edges"])
    assert json.loads(json.dumps(index)) == index


def test_redefinitions_and_assignment_shadowing_are_not_unique_targets():
    index = build_index(
        {
            "core.py": """
def check(): return True
def check(): return False
def process(): return check()
def run():
    process = other
    return process()
"""
        }
    )
    assert index["unresolved"] == 2
    assert len({node["id"] for node in index["nodes"]}) == 4


def test_javascript_typescript_and_tsx_ranges():
    index = build_index(
        {
            "app.ts": 'import { Page } from "./page"\nexport const count = (s: string): number => s.length;',
            "page.tsx": "export function Page(): JSX.Element {\n  return <span/>;\n}",
            "lib.js": "class Helper { load() { return perform() } }",
        }
    )
    assert not index["skipped"]
    assert {(d["qualified"], d["line"], d["end"]) for d in index["nodes"]} == {
        ("count", 2, 2),
        ("Page", 1, 3),
        ("Helper", 1, 1),
        ("Helper.load", 1, 1),
    }
    assert index["imports"][0]["target_module"] == "./page"
    assert index["unresolved"] == 1  # Dynamic JS dispatch is outside this pass.


def test_skips_are_visible_and_no_partial_ast_survives():
    files = {
        "broken.py": "def valid(): return 1\ndef broken(\n",
        "vendor/external.py": "def external(): pass",
        "big.py": "# hello\n" * 40000,
        "data.py": "hello\x00",
        "ignored.rs": "fn x() {}",
        "ok.py": "def valid(): return 1",
        "a.min.js": "let x = 7;" * 1024,
    }
    index = build_index(files)
    assert index["files"] == ["ok.py"]
    assert [n["name"] for n in index["nodes"]] == ["valid"]
    for path in files.keys() - {"ok.py"}:
        assert any(path in message for message in index["skipped"])
    assert [hit["path"] for hit in rank(index, files, "valid")] == ["ok.py"]


@pytest.mark.parametrize("arm", ["keyword", "lexical", "graph"])
def test_stable_unique_results_and_real_windows_late_in_file(arm):
    files = {
        "noise.py": "# caches cache\ndef unrelated(): return False\n",
        "cache.py": "# hello\n" * 690 + "def purge_cache():\n    raise KeyError('stale item')\n",
    }
    index = build_index(files)
    hits = rank(index, files, "purge_cache raises KeyError on stale item", arm)
    assert hits == rank(
        index, dict(reversed(files.items())), "purge_cache raises KeyError on stale item", arm
    )
    assert len(hits) == len({hit["path"] for hit in hits})
    assert hits[0]["path"] == "cache.py"
    assert hits[0]["symbol"] == "purge_cache"
    assert hits[0]["end"] == 692
    assert hits[0]["start"] > 650
    assert hits[0]["reason"]
    assert hits[0]["quote"] == "\n".join(files["cache.py"].splitlines()[hits[0]["start"] - 1 : 692])


def test_graph_changes_ranking_only_for_real_edges():
    files = {
        "feature.py": "from core import write\ndef send_report(): return write()",
        "core.py": "def write(): return 1",
        "unused.py": "def write(): return 2",
    }
    index = build_index(files)
    lexical = rank(index, files, "send_report")
    assisted = rank(index, files, "send_report", "graph")
    assert lexical[0]["path"] == assisted[0]["path"] == "feature.py"
    assert [hit["path"] for hit in assisted][1] == "core.py"
    assert assisted[1]["reason"] != lexical[1]["reason"]
    assert "feature.py" in assisted[1]["reason"]


def test_traceback_sites_and_long_symbols():
    files = {
        "a.py": "def work():\n" + "    pass\n" * 120 + "    raise ValueError('stale')\n",
        "tests/test_work.py": "def test_work():\n    raise ValueError('stale')\n",
    }
    query = 'File "/workspace/a.py", line 122, in work\nValueError: stale'
    hit = rank(build_index(files), files, query)[0]
    assert hit["path"] == "a.py"
    assert hit["start"] <= 122 <= hit["end"]
    assert "raise ValueError" in hit["quote"]
    assert len(hit["quote"].splitlines()) <= 40


def test_unknown_arm_is_rejected():
    with pytest.raises(ValueError):
        rank(build_index({}), {}, "a", "opaque")


def test_path_tokens_match_complete_names():
    files = {"a.py": "x = True", "beta.py": "y = False"}
    hits = rank(build_index(files), files, "bug in beta.py")
    assert hits[0]["path"] == "beta.py"
    assert "Path mentioned" not in hits[1]["reason"]


def test_aliased_and_nested_relative_imports_across_packages():
    files = {
        "pkg/__init__.py": "from . import sub",
        "pkg/sub.py": "def find(): pass",
        "pkg/other/use.py": "from ..sub import find as lookup\ndef run(): return lookup()",
        "user.py": "import pkg.sub\npkg.sub.find()",
    }
    index = build_index(files)
    assert all((c["target_file"], c["target"]) == ("pkg/sub.py", "find") for c in index["calls"])
    assert len(index["calls"]) == 2


def test_scope_stays_conservative_under_indirect_dispatch():
    index = build_index(
        {
            "core.py": """def save(): return False
def indirect(obj):
    return obj.save(), lookup()(), (lambda save: save())(obj)
"""
        }
    )
    assert index["unresolved"] == len(index["calls"]) == 5


def test_selection_budget_and_unindexed_sources():
    files = {f"mod{i:03}.py": "x = 3" for i in range(520)}
    index = build_index(files)
    assert len(index["files"]) == 512
    assert len(index["skipped"]) == 8
    assert rank(index, {"mod000.py": "changed = True"}, "changed") == []


def test_ambiguous_escape_warnings_are_not_logged(recwarn):
    index = build_index({"a.py": r'x = "\q"'})
    assert index["files"] == ["a.py"]
    assert not recwarn
