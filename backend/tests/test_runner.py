"""Offline policy checks. Guest execution is a separate, opt-in macOS replay."""

import json
import stat
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from bench import adjudicate
from runner import image, receipt, replay

DOCS = Path(__file__).resolve().parents[2] / "docs/phase2"


@pytest.mark.parametrize(
    "name", ["/home/a", "../init", "a//b", "a/../b", "a/./b", "a\x00b"]
)
def test_newc_rejects_unsafe_members(name):
    with pytest.raises(ValueError):
        image.Archive().add(name)


def test_directory_cannot_be_a_symlink_or_shadow_member():
    a = image.Archive()
    a.add("workspace/file", b"value")
    with pytest.raises(ValueError):
        a.add("workspace", b"value")
    a.add("link", b"/", stat.S_IFLNK | 0o777)
    with pytest.raises(ValueError):
        a.add("link/other", b"")
    data = a.end()
    assert data.startswith(b"070701") and len(data) % 512 == 0


def stage(vector):
    return {
        "state": "complete",
        "vector": vector,
        "seconds": 1,
        "exit": int("F" in vector),
    }


@pytest.mark.parametrize(
    ("before", "reference", "after", "outcome"),
    [
        ("FP", "PP", "PP", "verified"),
        ("PP", "PP", "PP", "preflight_failed"),
        ("FP", "FP", "PP", "preflight_failed"),
        ("FP", "PP", "FP", "regression_failed"),
        ("FP", "PP", "PF", "preservation_failed"),
        ("FP", "PP", "PS", "unavailable"),
        ("FP", "PP", "P", "unavailable"),
        ("FF", "PP", "PP", "preflight_failed"),
    ],
)
def test_runtime_requires_exact_vectors(before, reference, after, outcome):
    assert (
        replay.classify(stage(before), stage(reference), stage(after), 1, 1) == outcome
    )


def test_signed_assignment_requires_consistent_status():
    key = Ed25519PrivateKey.generate()
    record = {"FAIL_TO_PASS": '["regression"]', "PASS_TO_PASS": '["preservation"]'}
    stages = [stage("FP"), stage("PP"), stage("PP")]
    signed = receipt.issue(key, {"case": "synthetic"}, record, stages)
    public = key.public_key().public_bytes_raw().hex()
    adjudicate.verify_signature(signed["payload"], signed["signature"], public)
    assert adjudicate.evaluate(signed["payload"], record)["status"] == "solved"
    signed["payload"]["binding"]["case"] = "other"
    with pytest.raises(ValueError, match="signature"):
        adjudicate.verify_signature(signed["payload"], signed["signature"], public)
    stages[-1]["exit"] = 1
    with pytest.raises(ValueError, match="exit"):
        receipt.issue(key, {}, record, stages)


def test_recorded_replays_reconcile_all_assignments():
    cases = {}
    for name in ("original", "reviewed", "pytest"):
        run = json.loads((DOCS / f"runtime-{name}.json").read_text())
        assert run["release"] == replay.REVIEWED
        assert run["probes"]["spoof"]["state"] == "invalid_result"
        cases.update(run["cases"])
        for record in run["cases"].values():
            for candidate in record["candidates"].values():
                assert (
                    replay.classify(
                        record["before"],
                        record["accepted"],
                        candidate["after"],
                        record["fail"],
                        record["pass"],
                    )
                    == candidate["outcome"]
                )
    assert (
        sum(
            len(candidate["assignments"])
            for record in cases.values()
            for candidate in record["candidates"].values()
        )
        == 14
    )
    solved = {
        case
        for case, record in cases.items()
        if any(c["outcome"] == "verified" for c in record["candidates"].values())
    }
    assert solved == {"pytest-dev__pytest-6202", "pydata__xarray-4629"}


def test_cannot_apply_outside_workspace():
    with pytest.raises(ValueError):
        replay.apply({}, "--- a/file\n+++ b/../file\n@@ -1 +1 @@\n-a\n+b\n")


def test_invalid_group_is_recorded_without_filtering():
    from runner import machine

    with pytest.raises(ValueError, match="test IDs"):
        machine.validate_tests(["tests/test_ok.py::test_ok", "[100%]"])
    record = replay.invalid_group(
        {"fail_to_pass": 1, "pass_to_pass": 1}, {"patch": [["example", 0]]}
    )
    assert record["pass"] == 1
    assert record["before"]["state"] == "invalid_test_ids"
    assert record["candidates"]["patch"]["outcome"] == "unavailable"


def test_both_cohorts_reconcile_and_signatures_match():
    from bench.outcomes import audit

    assert audit() == json.loads((DOCS / "continuation/outcomes.json").read_text())
