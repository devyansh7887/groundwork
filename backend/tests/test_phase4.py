"""Offline scoring and evidence checks. No public network or inference."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from bench import corpus
from bench.freeze4 import COUNTS, ROOT
from bench.replay4 import ARMS, sparse
from bench.score4 import compare, grade, metrics


def test_top3_is_per_issue_and_mrr_truncates():
    assert metrics([1, 3, 5, 8, None]) == {
        "hit1": 1,
        "hit3": 2,
        "hit5": 3,
        "mrr8": 0.331667,
    }
    assert compare([1, 3, 4], [4, None, 2])["delta_pp"] == 33.333
    assert compare([1, 3, 4], [4, None, 2])["losses"] == 1


def test_sparse_uses_content_and_path_with_stable_ties():
    files = {"z.py": "same", "a.py": "same", "c.py": "target_term"}
    for cosine in [False, True]:
        assert sparse(files, "TARGET_TERM", cosine) == ["c.py", "a.py", "z.py"]
        assert sparse(files, "z", cosine)[0] == "z.py"


def test_error_is_a_miss_and_invalid_inputs_are_rejected():
    tasks = [{"case": "c", "repo": "django/django"}]
    row = {"case": "c", "error": "missing"}
    assert grade(tasks, [row], {"c": []})["scores"]["hybrid"]["hit3"] == 0
    with pytest.raises(ValueError, match="Missing"):
        grade(tasks, [], {"c": []})
    with pytest.raises(ValueError, match="Invalid prediction"):
        grade(
            tasks,
            [
                {
                    "case": "c",
                    "predictions": {a: ["f.py", "f.py"] for a in ARMS},
                    "sample": ["f.py"],
                }
            ],
            {"c": ["f.py"]},
        )


def test_frozen_report_reconciles():
    manifest = (ROOT / "manifest.json").read_bytes()
    assert (
        corpus.digest(manifest)
        == "1e871b7574ef9e4f05c31748890d2907792cdd45f6a93d9166925b2843d12bcf"
    )
    tasks = json.loads(manifest)
    assert len({t["case"] for t in tasks}) == sum(COUNTS.values()) == 108
    assert len({t["query_sha256"] for t in tasks}) == 108
    for path in [Path("phase2/heldout.json"), Path("benchmark/manifest.json")]:
        text = (ROOT.parent / path).read_text()
        assert all('"' + t["case"] + '"' not in text for t in tasks)
    run = ROOT / "run"
    predictions = list(
        map(json.loads, (run / "predictions.jsonl").read_text().splitlines())
    )
    labels = json.loads((run / "targets.json").read_text())
    assert grade(tasks, predictions, labels) == json.loads(
        (run / "summary.json").read_text()
    )


def test_window_audit_reconciles_with_frozen_rankings():
    run = ROOT / "run"
    predictions = list(
        map(json.loads, (run / "predictions.jsonl").read_text().splitlines())
    )
    labels = json.loads((run / "targets.json").read_text())
    *windows, end = map(json.loads, (run / "windows.jsonl").read_text().splitlines())
    totals = {
        key: 0
        for key in (
            "named",
            "unnamed",
            "named_hit",
            "unnamed_hit",
            "lines",
            "visible",
            "with_changes",
            "cases_with_hit",
        )
    }
    eligible_hits = 0
    for task, row in zip(predictions, windows, strict=True):
        assert task["case"] == row["case"]
        paths = [path for path, _, _ in row["locations"]]
        assert paths == task["predictions"]["hybrid"][:3]
        assert all(1 <= start <= stop for _, start, stop in row["locations"])
        hit = bool(set(paths).intersection(labels[row["case"]]))
        assert 0 <= row["visible"] <= row["lines"]
        assert not row["visible"] or hit
        eligible_hits += hit and row["lines"] > 0
        totals[row["group"]] += 1
        totals[row["group"] + "_hit"] += hit
        totals["with_changes"] += row["lines"] > 0
        totals["cases_with_hit"] += row["visible"] > 0
        for key in ("lines", "visible"):
            totals[key] += row[key]
    assert totals == end["totals"]
    assert (eligible_hits, totals["with_changes"], totals["cases_with_hit"]) == (
        77,
        89,
        41,
    )
    assert (totals["visible"], totals["lines"]) == (99, 464)


@pytest.mark.parametrize(
    "script, artifact",
    [
        ("agents.py", "agents-results.json"),
        ("figure.py", "retrieval.svg"),
    ],
)
def test_study_artifacts_regenerate(script, artifact):
    generated = subprocess.check_output([sys.executable, "-IB", str(ROOT / script)])
    assert generated == (ROOT / artifact).read_bytes()
