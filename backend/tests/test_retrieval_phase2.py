"""Small offline contracts. Never run target repository code."""

import json

import pytest

from bench import phase2
from ingestor import INDEX_FILE, select
from retrieval import build_index, rank


def test_sample_prioritizes_named_large_modules_and_excludes_unsafe_paths():
    sizes = {f"tests/test_core_{i}.py": 1200 for i in range(135)}
    sizes |= {f"pkg/module_{i}.py": 65536 for i in range(134)}
    sizes |= {
        "core.py": INDEX_FILE,
        "huge.py": INDEX_FILE + 1,
        "../core.py": 3,
        ".env.py": 4,
    }
    query = "Error in core.py and tests/test_core_8.py"
    new = select(sizes, query, improved=True)
    assert new[:2] == ["core.py", "tests/test_core_8.py"]
    assert new == select(dict(reversed(sizes.items())), query, improved=True)
    assert not {"huge.py", "../core.py", ".env.py"}.intersection(new)
    assert sum(sizes[name] for name in new) <= 4 * 1024**2
    assert "core.py" not in select(sizes, query)
    assert (
        len(select({f"pkg/p{i}.py": 200 for i in range(180)}, query, improved=True))
        == 128
    )


def test_hybrid_uses_inner_trace_frame_and_preserves_exact_byte_scope():
    source = "def request():\r\n" + "    f()\r\n" * 93 + "    return response\r\n"
    files = {"src/core.py": source, "tests/test_api.py": "def request(): pass\n"}
    query = 'request crashes\n File "/tmp/src/core.py", line 9\n File "/tmp/src/core.py", line 92'
    index = build_index(files)
    first = rank(index, files, query, "hybrid")[0]
    assert first["path"] == "src/core.py" and not first["symbol"]
    assert first["start"] <= 92 <= first["end"] < first["start"] + 40
    assert first["quote"] == "\n".join(
        source.splitlines()[first["start"] - 1 : first["end"]]
    )
    assert "line 92" in first["reason"]
    files["src/core.py"] += "changed"
    assert not any(
        r["path"] == "src/core.py" for r in rank(index, files, query, "hybrid")
    )


def test_title_qualified_api_and_environment_dump():
    files = {
        "parser.py": "class Parts:\n    def parse_size(self): return 0\n",
        "tests/test_parse_size.py": "def test_parse_size(): pass\n" * 3,
        "versions.py": "def details(): return 'versions'\n",
    }
    query = (
        "Parts.parse_size() raises\n## System Information\n" + "versions details " * 200
    )
    first = rank(build_index(files), files, query, arm="hybrid")[0]
    assert first["path"] == "parser.py" and first["symbol"] == "Parts.parse_size"


def test_heldout_disjoint_and_omissions_are_applied():
    held = json.loads(phase2.MANIFEST.read_text())
    old = json.loads((phase2.corpus.DOCS / "manifest.json").read_text())
    assert held["selection_sha256"] == phase2.corpus.digest(
        phase2.SELECTION.read_bytes()
    )
    assert len(held["tasks"]) >= 30
    assert len({t["repo"] for t in held["tasks"]}) >= 5
    for field in ("case", "issue"):
        assert len({t[field] for t in held["tasks"] + old["tasks"]}) == len(
            held["tasks"] + old["tasks"]
        )
    assert (
        phase2._statement("title\r\nhint\nrepro\nfix", [[2, 2], [4, None]])
        == "title\r\nrepro\n"
    )


def test_solver_only_receives_pinned_statement_and_bounded_base_sources(monkeypatch):
    raw = {"main.py": b"pass\n", "hints.md": b"private", "../file.py": b"forbidden"}
    task = {
        "split": "heldout",
        "case": "app-1",
        "omit_lines": [[2, None]],
        "tree_sha256": phase2._tree_digest(raw),
        "solver_sha256": phase2.corpus.digest(b"title\n"),
    }
    monkeypatch.setattr(phase2, "load_tasks", lambda **kw: [task])
    monkeypatch.setattr(phase2.corpus, "snapshot", lambda *args, **kw: raw)
    monkeypatch.setattr(
        phase2.corpus,
        "dataset",
        lambda **kw: {
            "app-1": {
                "problem_statement": "title\nfix",
                "patch": "gold",
                "test_patch": "hidden",
            }
        },
    )
    assert phase2.solver_input(task) == ("title\n", {"main.py": "pass\n"})
    with pytest.raises(ValueError, match="Unpinned"):
        phase2.solver_input(dict(task, omit_lines=[]))
    raw["main.py"] = b"changed"
    with pytest.raises(ValueError, match="input digest"):
        phase2.solver_input(task)


def test_oversized_line_does_not_escape_context_limit_or_return_partial_quote():
    files = {"oversize.py": "value = '" + "x" * 7000 + "'\n"}
    index = build_index(files)
    assert index["skipped"] == ["oversize.py: long line limit"]
    assert rank(index, files, "value", "hybrid") == []
    row = "value = '" + "x" * 3500 + "'"
    files = {"large.py": f"{row}\n{row}\n"}
    index = build_index(files)
    assert index["files"] == ["large.py"]
    assert rank(index, files, "value", "hybrid")[0]["quote"] == row


def test_measures_function_centers_separately_from_exact_changed_lines():
    from bench.phase2_retrieval import score

    raw = {
        "code.py": b"def outer():\n    def inner():\n        return 1\n    return inner()\n"
    }
    patch = "diff --git a/code.py b/code.py\n@@ -3 +3 @@\n-        return 1\n+        return 2\n"
    item = {
        "path": "code.py",
        "start": 2,
        "end": 2,
        "quote": "    def inner():",
        "status": "observed",
    }
    result = {"selected": set(raw), "indexed": set(raw), "windows": [item]}
    metric = score(raw, patch, result)
    assert metric["function_hit"] is True
    assert metric["line_hit"] is False
    assert metric["changed_functions"] == metric["function_matches"] == 1
    assert metric["hit1"] and metric["mrr8"] == 1
    item["quote"] = "mismatch"
    with pytest.raises(ValueError, match="exact pre-fix"):
        score(raw, patch, result)


def test_pure_insertions_and_infrastructure_failures_are_unknown(monkeypatch):
    from bench.phase2_retrieval import ARMS, _run_task, score, summarize

    patch = "diff --git a/code.py b/code.py\n@@ -1,0 +1 @@\n+print(0)\n"
    metric = score({}, patch, {"selected": set(), "indexed": set(), "windows": []})
    assert metric["function_hit"] is metric["line_hit"] is None
    assert metric["hit3"] is False
    task = {"case": "unavailable", "sha": "a" * 40}

    def unavailable(*_, **kw):
        raise FileNotFoundError("sensitive path")

    monkeypatch.setattr(phase2, "inputs", unavailable)
    rows = _run_task(task, {}, 0, {})
    assert len(rows) == len(ARMS)
    assert all(
        r["status"] == "infra_error" and r["error"] == "FileNotFoundError" for r in rows
    )
    assert summarize(rows, [task])["arms"]["hybrid"]["hit3"]["n"] == 0
    with pytest.raises(ValueError, match="duplicate"):
        summarize(rows + rows, [task])
