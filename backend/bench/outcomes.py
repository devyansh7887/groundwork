"""Reconcile the two paired batches, local VM vectors and signed continuation evidence."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from bench import adjudicate, corpus, phase2
from bench.adjudicate import require
from bench.corpus import digest
from runner import receipt, replay

OUT = phase2.DOCS / "continuation"


def read(path: Path) -> dict:
    return json.loads(path.read_bytes())


def audit(*, offline_dataset: bool = False) -> dict:
    tasks = read(phase2.MANIFEST)["tasks"]
    first = read(phase2.DOCS / "runtime-reviewed.json")["cases"]
    later = read(phase2.DOCS / "runtime-continuation.json")
    data = corpus.dataset(offline=True) if offline_dataset else {}
    receipts = OUT / "receipts"
    checked = set()
    assignments = set()
    summary = {}
    for model in ("1.5b", "7b"):
        counts = Counter(
            verified=0,
            regression_failed=0,
            preservation_failed=0,
            preflight_failed=0,
            unavailable=0,
        )
        for folder, group, runtime in (
            (phase2.DOCS / "models", tasks[:5], first),
            (OUT / "data", tasks[5:], later["cases"]),
        ):
            rows = (folder / f"solver-{model}-hybrid.jsonl").read_text().splitlines()
            for task, line in zip(group, rows, strict=True):
                row = json.loads(line)
                case = task["case"]
                require(
                    (row["case"], row["sha"], row["model"])
                    == (case, task["sha"], model),
                    "mismatched task",
                )
                counts["assigned"] += 1
                if row["status"] != "pending":
                    require(
                        not any(a["patch"] for a in row["attempts"]), "unscored draft"
                    )
                    counts["no_patch"] += 1
                    continue
                counts["applicable"] += 1
                index = len(row["attempts"]) - 1
                key = row["attempts"][index]["patch"]
                record = runtime[case]
                candidate = record["candidates"][key]
                require(
                    [model + "-hybrid", index] in candidate["assignments"],
                    "wrong assignment",
                )
                require(
                    record["tree"] == task["tree_sha256"]
                    and record["task"] == digest(task),
                    "unbound snapshot",
                )
                fail, passed = task["fail_to_pass"], task["pass_to_pass"]
                require(
                    (record["fail"], record["pass"]) == (fail, passed),
                    "wrong test groups",
                )
                stages = [record["before"], record["accepted"], candidate["after"]]
                for s in stages:
                    if s["state"] == "complete":
                        vector = s["vector"]
                        require(
                            len(vector) == fail + passed
                            and set(vector) <= {"P", "F"}
                            and s["exit"] == int("F" in vector),
                            "invalid completed stage",
                        )
                outcome = replay.classify(*stages, fail, passed)
                require(candidate["outcome"] == outcome, "wrong outcome")
                counts[outcome] += 1
                is_later = runtime is later["cases"]
                if is_later:
                    assignments.add((case, key, model + "-hybrid", index))
                if outcome in ("preflight_failed", "unavailable"):
                    counts["unknown"] += 1
                    continue
                counts["adjudicated"] += 1
                counts["preserved"] += int("F" not in stages[2]["vector"][fail:])
                if not is_later:
                    continue
                (batch,) = [b for b in later["batches"] if case in b["cases"]]
                bound = receipt.binding(
                    row, task, index, batch["runner"], record["image"]
                )
                name = digest(bound) + ".json"
                signed = read(receipts / name)
                payload = signed["payload"]
                adjudicate.verify_signature(
                    payload, signed["signature"], batch["public_key"]
                )
                require(
                    payload["binding"] == bound and payload["applied"] is True,
                    "wrong receipt",
                )
                for label, stage in zip(
                    ("before", "accepted", "after"), stages, strict=True
                ):
                    require(
                        Counter(payload[label].values())
                        == Counter(
                            {
                                "passed": stage["vector"].count("P"),
                                "failed": stage["vector"].count("F"),
                            }
                        ),
                        "receipt counts",
                    )
                if offline_dataset:
                    policy = {
                        "public_key": batch["public_key"],
                        "runner": batch["runner"],
                        "config": row["config"],
                        "images": {case: record["image"]},
                    }
                    result = adjudicate.adjudicate(
                        row, task, data[case], index, policy, receipts
                    )
                    require(
                        result["status"]
                        == ("solved" if outcome == "verified" else "wrong"),
                        "adjudication mismatch",
                    )
                checked.add(name)
        summary[model] = dict(counts)
    require(checked == {p.name for p in receipts.glob("*.json")}, "unused receipt")
    require(
        assignments
        == {
            (case, key, arm, i)
            for case, record in later["cases"].items()
            for key, c in record["candidates"].items()
            for arm, i in c["assignments"]
        },
        "unmatched candidate",
    )
    return {"models": summary, "signed": len(checked)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline-dataset", action="store_true")
    print(
        json.dumps(audit(offline_dataset=parser.parse_args().offline_dataset), indent=2)
    )
