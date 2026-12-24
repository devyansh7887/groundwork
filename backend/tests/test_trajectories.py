"""Exercise real SDK export and audit the published evaluation without a model or VM."""

import json
import re
from collections import Counter
from pathlib import Path

import pytest

import provider
import telemetry
from bench import solve

DOCS = Path(__file__).resolve().parents[2] / "docs/phase2"
RUN = DOCS / "continuation"


def rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines()]


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", [False, True], ids=["abstain", "retrieval-error"])
async def test_redacted_solver_outcomes(tmp_path, monkeypatch, failure):
    path = tmp_path / "run.jsonl"
    monkeypatch.setenv("GROUNDWORK_TRACE", str(path))
    monkeypatch.delenv("GROUNDWORK_OTLP_PORT", raising=False)
    tp = telemetry.build_provider()
    monkeypatch.setattr(telemetry, "_tracer", tp.get_tracer("groundwork"))

    async def abstain(*args, **kwargs):
        reply = '{"action":"abstain","summary":"PRIVATE_output","edits":[]}'
        return provider.Reply(reply, 10, 0.1, "ok", 6, 4)

    def broken(*args, **kwargs):
        raise RuntimeError("PRIVATE_error")

    def sample(*args, **kwargs):
        return "Fix example PRIVATE_issue", {
            "example.py": "def example():\n    return 'PRIVATE_body'\n"
        }

    monkeypatch.setattr(solve.phase2, "solver_input", sample)
    monkeypatch.setattr(provider, "request", abstain)
    monkeypatch.setattr(provider, "MODE", "local")
    if failure:
        monkeypatch.setattr(solve.retrieval, "rank", broken)
    task = {"case": "fixture", "sha": "a" * 40}
    try:
        result = await solve.run_one(task, "hybrid", "7b", "fixture")
    finally:
        tp.shutdown()
    assert "PRIVATE" not in path.read_text()
    spans = {s["stage"]: s for s in rows(path)}
    assert spans["retrieval"]["parent"] == spans["solve"]["span"]
    assert spans["solve"]["outcome"] == result["status"]
    if failure:
        assert result["status"] == "infra_error"
        assert spans["retrieval"]["outcome"] == "error"
        assert "patching" not in spans
    else:
        assert result["status"] == "no_patch"
        assert spans["patching"]["outcome"] == "abstained"


@pytest.mark.parametrize("model", ["1.5b", "7b"])
def test_saved_solver_trees(model):
    data = RUN / "data"
    spans = rows(data / f"{model}.trace.jsonl")
    records = rows(data / f"solver-{model}-hybrid.jsonl")
    roots = {s["task_id"]: s for s in spans if s["parent"] is None}
    assert len(roots) == len(records) == 25
    assert len({s["trace"] for s in spans}) == len(roots)
    by_id = {s["span"]: s for s in spans}
    assert len(by_id) == len(spans)
    for record in records:
        root = roots[record["case"]]
        assert root["stage"] == "solve" and root["outcome"] == record["status"]
        assert root["target_sha"] == record["sha"]
        tree = [s for s in spans if s["task_id"] == record["case"]]
        assert sum(s.get("tokens", 0) for s in tree) == record["tokens"]
        for span in tree:
            for key in ("trace", "run_id", "target_sha", "agent_sha"):
                assert span[key] == root[key]
            # SimpleSpanProcessor writes a child when it ends, before its parent.
            if span is not root:
                assert tree.index(by_id[span["parent"]]) > tree.index(span)
        if model == "1.5b" and record["case"] == "sphinx-doc__sphinx-8269":
            assert [s["outcome"] for s in tree if s["stage"] == "tool.edit"] == [
                "error",
                "ok",
            ]
            assert root["outcome"] == "pending"


def test_saved_vm_outcomes():
    tasks = {
        t["case"]: t for t in json.loads((DOCS / "heldout.json").read_text())["tasks"]
    }
    cases = json.loads((DOCS / "runtime-continuation.json").read_text())["cases"]
    spans = rows(RUN / "runtime.trace.jsonl")
    fields = {
        "stage",
        "trace",
        "span",
        "parent",
        "ms",
        "run_id",
        "agent_sha",
        "task_id",
        "target_sha",
        "dependencies",
        "retries",
        "outcome",
    }
    assert len({s["trace"] for s in spans}) == len(spans)
    actual = {}
    guests = Counter()
    rejected = []
    for s in spans:
        case = s["task_id"]
        assert s["parent"] is None and s["target_sha"] == tasks[case]["sha"]
        assert re.fullmatch("[0-9a-f]{32}", s["trace"])
        assert re.fullmatch("[0-9a-f]{16}", s["span"])
        if s["stage"] == "guest" and s["outcome"] == "error":
            assert set(s) == fields
            rejected.append(case)
        elif s["stage"] == "guest":
            assert set(s) == fields | {"test_count", "failed"}
            guests[case, s["outcome"], s["test_count"], s["failed"]] += 1
        else:
            assert s["stage"] == "checks.independent"
            assert set(s) == fields | {"patch_sha256"}
            key = (case, s["patch_sha256"])
            assert key not in actual
            actual[key] = s["outcome"]
    expected = {}
    for case, results in cases.items():
        if case in rejected:
            assert (
                results["before"]["state"]
                == results["accepted"]["state"]
                == "invalid_test_ids"
            )
            (skipped,) = results["candidates"].values()
            assert skipped["after"]["state"] == "invalid_test_ids"
            assert skipped["outcome"] == "unavailable"
            continue
        for key, candidate in results["candidates"].items():
            expected[case, key] = candidate["outcome"]
        outputs = [results["before"], results["accepted"]]
        outputs.extend(c["after"] for c in results["candidates"].values())
        for output in outputs:
            guests[
                case,
                output["state"],
                results["fail"] + results["pass"],
                output.get("vector", "").count("F"),
            ] -= 1
    assert guests == Counter()
    assert actual == expected
    drafts = {
        (r["case"], r["patch"])
        for r in json.loads((RUN / "rechecked.json").read_text())
    }
    assert rejected == ["pytest-dev__pytest-7521"]
    assert set(actual) <= drafts
    assert [case for case, patch in drafts - set(actual)] == ["pytest-dev__pytest-7521"]
