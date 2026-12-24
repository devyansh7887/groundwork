"""Offline fixtures for the benchmark. No target code, model or GitHub API required."""

import asyncio
import io
import json
import zipfile

import pytest

from bench import corpus
from bench.adjudicate import evaluate
from bench.audit import changed_lines, inspect, totals
from bench.corpus import DOCS, digest
from bench.report import arm_report, compare, join
from bench.run import generate

DIFF = """diff --git a/source.py b/source.py
--- a/source.py
+++ b/source.py
@@ -1,2 +1,2 @@
 return1
-return2
+return3
"""
TASK = {"case": "fixture", "sha": "b" * 40, "split": "pilot"}
SPEC = {
    "arms": {"baseline": "keyword", "groundwork": "graph", "no_graph": "lexical"},
    "tasks": [TASK],
    "repeats": [0, 1],
}
CONFIG = {"manifest": digest(SPEC), "model": "unit-test"}
RECORD = {
    "patch": DIFF,
    "FAIL_TO_PASS": '["regression"]',
    "PASS_TO_PASS": '["existing"]',
}
DATA = {"fixture": RECORD}
FAIL, PASS = digest(b"regression"), digest(b"existing")


def row(**kwargs):
    return {
        "case": "fixture",
        "repeat": 0,
        "arm": "groundwork",
        "sample": "e" * 64,
        "config": digest(CONFIG),
        "sha": TASK["sha"],
        "top3": ["source.py"],
        "hit": True,
        "status": "pending",
        "seconds": 1,
        "tokens": 1,
        "usd": 0,
        "attempts": [{"patch": "f" * 64}],
        **kwargs,
    }


def stage():
    return {FAIL: "passed", PASS: "passed"}


def payload(**kwargs):
    return {
        "before": {FAIL: "failed", PASS: "passed"},
        "accepted": stage(),
        "after": stage(),
        "applied": True,
        "seconds": 1.5,
        **kwargs,
    }


def test_manifest_is_frozen_and_disjoint():
    spec = json.loads((DOCS / "manifest.json").read_text())
    assert len({t["case"] for t in spec["tasks"]}) == 35
    assert len({t["issue"] for t in spec["tasks"]}) == 35
    assert len({t["repo"] for t in spec["tasks"] if t["split"] == "locked"}) >= 5
    for split, n in (("pilot", 5), ("locked", 30)):
        tasks = [t for t in spec["tasks"] if t["split"] == split]
        assert len(tasks) == n
        for task in tasks:
            assert task["fail_to_pass"] > 0 and task["pass_to_pass"] > 0
            assert len(task["sha"]) == 40
            assert task["pull"].rsplit("/", 1)[-1] != task["issue"].rsplit("/", 1)[-1]
        records = list(
            map(json.loads, (DOCS / f"{split}.jsonl").read_text().splitlines())
        )
        expected = {(t["case"], a, 0) for t in tasks for a in spec["arms"]}
        assert len(records) == len(expected)
        assert {(r["case"], r["arm"], r["repeat"]) for r in records} == expected
        assert all(r["status"] == "retrieved" for r in records)


@pytest.mark.parametrize(
    "bad",
    [
        {"status": "solved"},
        {"applies": True},
        {"first_solved": True},
        {"seconds": float("nan")},
        {"usd": -1},
        {"tokens": False},
        {"repeat": True},
        {"sha": "e" * 40},
        {"case": "typo"},
        {"repeat": 5},
        {"hit": False},
        {"top3": ["source.py"] * 5},
        {"config": "f" * 64},
        {"arm": "baseline", "attempts": [{"patch": None}] * 2},
        {"attempts": [{"patch": "xxx"}]},
        {"status": "retrieved"},
    ],
)
def test_invalid_join(bad):
    with pytest.raises(ValueError):
        join(SPEC, "pilot", [row(**bad)], CONFIG, DATA)


def test_missing_repeat_pending_and_duplicate():
    rows = join(SPEC, "pilot", [row(), row(repeat=1)], CONFIG, DATA)
    assert len(rows) == 6
    report = arm_report(rows)
    assert report["counts"] == {"missing": 4, "pending": 2}
    assert report["solved"] == {"yes": 0, "no": 0, "unknown": 6}
    assert report["usd"] == {"n": 2, "total": 0}
    assert report["usd_per_solve"] is None
    with pytest.raises(ValueError):
        join(SPEC, "pilot", [row(), row()], CONFIG, DATA)
    with pytest.raises(ValueError):
        join(SPEC, "pilot", [row(), row(arm="baseline", sample="d" * 64)], CONFIG, DATA)


def test_resample_by_issue_excludes_missing_and_provider_failure():
    pairs = []
    for case, repeat, a, b in [
        ("A", 0, "solved", "wrong"),
        ("A", 1, "solved", "wrong"),
        ("B", 0, "timeout", "solved"),
        ("C", 1, "infra_error", "solved"),
    ]:
        pairs.extend(
            [
                row(case=case, repeat=repeat, status=a),
                row(case=case, repeat=repeat, status=b, arm="baseline"),
            ]
        )
    result = compare(pairs, "groundwork", "baseline", "solved")
    assert result["wins"] == 2 and result["losses"] == 1
    assert result["paired"] == 3 and result["issues"] == 2 and result["excluded"] == 1
    assert result["delta"] == 0 and result["ci95"] == [-1, 1]
    assert compare(list(reversed(pairs)), "groundwork", "baseline", "solved") == result


def test_no_fabricated_timing_or_cost():
    assert arm_report([row(status="solved", usd=0)])["usd_per_solve"] == 0
    assert arm_report([row(status="solved", usd=None)])["usd_per_solve"] is None
    assert arm_report([row(status="solved", seconds=None)])["seconds"][95] is None


@pytest.mark.parametrize(
    "bad",
    [
        {"before": stage()},
        {"before": {FAIL: "failed", PASS: "failed"}},
        {"accepted": {FAIL: "failed", PASS: "passed"}},
        {"after": {}},
        {"after": {FAIL: "passed", PASS: "skipped"}},
        {"after": {FAIL: "passed", PASS: "passed", "new": "passed"}},
        {"applied": False},
        {"applied": 1},
        {"seconds": 121},
    ],
)
def test_bad_runner_records(bad):
    with pytest.raises(ValueError):
        evaluate(payload(**bad), RECORD)


def test_independent_states():
    assert evaluate(payload(), RECORD)["status"] == "solved"
    wrong = evaluate(payload(after={FAIL: "failed", PASS: "passed"}), RECORD)
    assert wrong["applies"] and not wrong["fixed"] and wrong["suite_clean"]
    regression = evaluate(payload(after={FAIL: "passed", PASS: "failed"}), RECORD)
    assert (
        regression["status"] == "wrong"
        and regression["fixed"]
        and not regression["suite_clean"]
    )
    assert not evaluate(payload(applied=False, after=None), RECORD)["applies"]


def test_quote_validation_and_edit_coverage():
    assert changed_lines(DIFF) == {("source.py", 2)}
    raw = {"source.py": b"return1\r\nreturn2\r\n"}
    window = {
        "path": "source.py",
        "start": 2,
        "end": 2,
        "quote": "return2",
        "sha": "a",
        "status": "observed",
    }
    result = inspect(
        [window, dict(window, quote="wrong"), dict(window, sha="stale")], raw, "a", DIFF
    )
    scores = totals([{"arm": "groundwork", **result}])["groundwork"]
    assert scores["literal_precision_pct"] == pytest.approx(100 / 3)
    assert scores["changed_line_coverage_pct"] == 100


def test_static_check_and_no_extraction(monkeypatch, tmp_path):
    sha = "d" * 40
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as zf:
        zf.comment = sha.encode()
        for name in ["source.py", "../escape", ".git/config", "x\\evil.py"]:
            zf.writestr(f"r-{sha}/{name}", b"return1\nreturn2\n")
    monkeypatch.setattr(corpus, "fetch", lambda *a, **k: archive.getvalue())
    task = {"repo": "a/r", "sha": sha, "case": "a__r-100"}
    sources = corpus.snapshot(task, offline=True)
    assert set(sources) == {"source.py"}
    assert corpus.applies(sources, DIFF) and not corpus.applies({}, DIFF)
    with pytest.raises(ValueError):
        corpus.applies(sources, DIFF.replace("source.py", "../source.py"))
    with pytest.raises(ValueError):
        corpus.snapshot(dict(task, sha="e" * 40), offline=True)


def test_solver_boundary_and_redaction(monkeypatch, tmp_path):
    import contribution_drafter

    repairs = []

    async def fake(files, windows, issue, sha, repair):
        assert issue == {"title": "title", "body": "body"} and sha == TASK["sha"]
        repairs.append(repair)
        return {
            "tokens": 10,
            "usd": 0,
            "attempts": [
                {"diff": "private", "tokens": 10, "error": "redacted", "applies": False}
            ],
        }

    monkeypatch.setattr(contribution_drafter, "draft", fake)
    for arm in SPEC["arms"]:
        event = row(arm=arm)
        asyncio.run(generate(event, "title\nbody", {}, [], tmp_path, 2))
        assert "private" not in json.dumps(event) and "redacted" not in json.dumps(
            event
        )
        assert event["status"] == "pending"
        assert (tmp_path / (digest(b"private") + ".patch")).read_text() == "private"
    assert repairs == [False, True, True]


@pytest.mark.parametrize("status", ["timeout", "infra_error"])
def test_model_failure_preserves_checked_retrieval(status):
    event = row(status=status, error="provider_429", sampled_target=True)
    event.pop("attempts")
    result = join(SPEC, "pilot", [event], CONFIG, DATA)
    assert arm_report(result)["hit"] == {"yes": 1, "no": 0, "unknown": 5}
    event["hit"] = False
    with pytest.raises(ValueError, match="incorrect gold join"):
        join(SPEC, "pilot", [event], CONFIG, DATA)
    for key in ("sample", "sampled_target", "top3", "hit"):
        del event[key]
    assert arm_report(join(SPEC, "pilot", [event], CONFIG, DATA))["hit"]["unknown"] == 6


def test_null_repair_preserves_pending_candidate():
    event = row(attempts=[{"patch": "e" * 64}, {"patch": None}])
    result = arm_report(join(SPEC, "pilot", [event], CONFIG, DATA))
    assert result["counts"] == {"pending": 1, "missing": 5}
    assert result["solved"]["unknown"] == 6


@pytest.mark.parametrize(
    "bad",
    [
        {"runner_s": 123},
        {"attempts": [{"patch": None, "git_check": True}], "status": "no_patch"},
        {"seconds": True},
        {"attempts": [{"patch": "f" * 64, "tokens": -1}]},
        {"status": "infra_error", "hit": False},
        {"sampled_target": False},
        {"error": "untrusted failed source\nraw code"},
    ],
)
def test_reject_untrusted_metadata(bad):
    with pytest.raises(ValueError):
        join(SPEC, "pilot", [row(**bad)], CONFIG, DATA)


def test_signed_runner_artifact_and_cross_task_replay(tmp_path):
    ed25519 = pytest.importorskip(
        "cryptography.hazmat.primitives.asymmetric.ed25519",
        reason="signature integration needs bench/requirements.txt",
    )
    private = ed25519.Ed25519PrivateKey.generate()
    event = row(attempts=[{"patch": None}, {"patch": "f" * 64}])
    policy = {
        "images": {"fixture": "sha256:" + "1" * 64},
        "runner": "2" * 64,
        "public_key": private.public_key().public_bytes_raw().hex(),
        "config": event["config"],
    }
    binding = {
        k: event[k] for k in ("config", "case", "sha", "arm", "repeat", "sample")
    }
    binding.update(
        task=digest(TASK),
        attempt=1,
        version=corpus.CHECKER,
        runner=policy["runner"],
        patch="f" * 64,
        image=policy["images"]["fixture"],
    )
    target = tmp_path / (digest(binding) + ".json")

    def signed(result):
        return {
            "payload": result,
            "signature": private.sign(bytes.fromhex(digest(result))).hex(),
        }

    def report():
        return arm_report(join(SPEC, "pilot", [event], CONFIG, DATA, policy, tmp_path))

    assert report()["solved"]["unknown"] == 6
    result = signed(payload(binding=binding))
    target.write_text(json.dumps(result))
    assert report()["first_solved"]["no"] == 1
    assert report()["solved"]["yes"] == 1
    result["payload"]["applied"] = False
    target.write_text(json.dumps(result))
    with pytest.raises(ValueError, match="signature"):
        report()
    for field in (
        "case",
        "arm",
        "patch",
        "sha",
        "attempt",
        "image",
        "repeat",
        "runner",
        "sample",
    ):
        target.write_text(
            json.dumps(signed(payload(binding={**binding, field: "wrong"})))
        )
        with pytest.raises(ValueError, match="mismatched"):
            report()
    target.write_text(json.dumps({"solved": True}))
    with pytest.raises(ValueError, match="envelope"):
        report()


def test_independent_git_replay(tmp_path):
    from bench.recheck import recheck

    blob = DIFF.partition("\n")[2].encode()
    key = digest(blob)
    target = tmp_path / (key + ".patch")
    target.write_bytes(blob)
    sources = {"source.py": b"return1\nreturn2\n"}
    assert recheck(key, tmp_path, sources, list(sources)) == ("source.py", True)
    assert not recheck(key, tmp_path, {"source.py": b"other\n"}, list(sources))[1]
    with pytest.raises(ValueError, match="scope"):
        recheck(key, tmp_path, sources, [])
    target.write_bytes(blob + b"forge")
    with pytest.raises(ValueError, match="mismatch"):
        recheck(key, tmp_path, sources, list(sources))


@pytest.mark.parametrize("outage", [True, False])
def test_usage_missing_is_independent_of_provider_failure(monkeypatch, tmp_path, outage):
    import provider

    async def complete(payload):
        if outage and "correction" in payload:
            raise provider.ProviderError("Rate limited.", 429)
        return provider.Edit(path="", before="", after=""), None

    monkeypatch.setattr(provider, "complete", complete)
    event = {"arm": "groundwork", "sha": "a" * 40}
    source = "def f():\n    return 0\n"
    window = {"path": "a.py", "start": 1, "quote": source, "status": "observed"}
    asyncio.run(generate(event, "bug", {"a.py": source}, [window], tmp_path, 2))
    assert event["tokens"] is None
    assert len(event["attempts"]) == 2
    assert event["status"] == ("infra_error" if outage else "no_patch")


def test_draft_overlap_requires_same_old_line_and_path():
    from bench.recheck import overlaps

    patch = DIFF.partition("\n")[2].encode()
    key = digest(patch)
    assert overlaps("source.py", patch, key, DIFF)
    assert not overlaps("source.py", patch, key, DIFF.replace("source.py", "b.py"))
    assert not overlaps("source.py", patch, key, DIFF.replace("-1,2", "-4,2"))
    assert not overlaps("source.py", patch, key, DIFF.replace("-return2\n", ""))
    with pytest.raises(ValueError, match="mismatch"):
        overlaps("source.py", patch + b"x", key, DIFF)
