"""Cross-check the VM follow-up vectors against the frozen assignments."""

import json
from pathlib import Path

import pytest

from bench import recover
from bench.corpus import digest
from runner import replay


def test_expand_all_ambiguous_parameters():
    short = list(dict.fromkeys(name.split(" ")[0] for name in recover.LOCK["expand"]))
    assert len(short) == 5
    result = recover.expand(["extra.py::test_one", *short])
    assert result[0] == "extra.py::test_one"
    assert sorted(result[1:]) == sorted(recover.LOCK["expand"])
    with pytest.raises(ValueError):
        recover.expand(short[1:])
    with pytest.raises(ValueError):
        recover.expand(short + short)


def test_followup_records_reconcile():
    records = json.loads((recover.DOCS / "verification.json").read_text())
    assert digest(recover.LOCK) == records["lock"]
    assert digest(Path(recover.__file__).read_bytes()) == records["script"]
    previous = recover.pinned()
    assert {case.split("-")[-1] for case in records["cases"]} == recover.IDS
    for case, data in records["cases"].items():
        old = previous[case]
        expanded = case.split("-")[-1] in recover.EXPAND
        assert data["expanded"] is expanded
        assert data["task"] == old["task"]
        assert data["fail"] == old["fail"]
        assert data["pass"] == old["pass"] + int(expanded)
        assert data["candidates"].keys() == old["candidates"].keys()
        for key, item in data["candidates"].items():
            assert item["assignments"] == old["candidates"][key]["assignments"]
            assert item["outcome"] == replay.classify(
                data["before"],
                data["accepted"],
                item["after"],
                data["fail"],
                data["pass"],
            )
            for step in data["before"], data["accepted"], item["after"]:
                if step["state"] == "complete":
                    assert len(step["vector"]) == data["fail"] + data["pass"]
                    assert set(step["vector"]) <= set("PF")
                    assert step["exit"] == int("F" in step["vector"])
