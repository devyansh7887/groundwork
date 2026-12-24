"""Verify pairing, budgets and trace metadata from committed evidence alone."""

import hashlib
import json
import math
import statistics
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
PHASE = HERE.parent
PRIOR = PHASE / "models"
DATA = HERE / "data"


def rows(file: Path) -> list[dict]:
    return [json.loads(s) for s in file.read_text().splitlines()]


def digest(value: object) -> str:
    raw = json.dumps(value, separators=(",", ":"), sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def check_trace(model: str, data: list[dict]) -> None:
    spans = rows(DATA / f"{model}.trace.jsonl")
    allowed = {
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
        "tools",
        "prompt_version",
        "provider",
        "model_version",
        "output_limit",
        "tokens",
        "usd",
    }
    roots = [s for s in spans if s["parent"] is None]
    for root, row in zip(roots, data, strict=True):
        if (root["stage"], root["task_id"], root["outcome"]) != (
            "solve",
            row["case"],
            row["status"],
        ):
            raise ValueError("Trace and assignment disagree")
    by_id = {s["span"]: s for s in spans}
    for s in spans:
        if set(s) - allowed:
            raise ValueError("Review unexpected telemetry fields")
        if s["parent"]:
            parent = by_id[s["parent"]]
            if any(
                parent[k] != s[k] for k in ("task_id", "target_sha", "trace", "run_id")
            ):
                raise ValueError("Unrelated parent span")


def summarize(model: str, records: list[dict]) -> dict:
    calls = [a for row in records for a in row["attempts"]]
    last = [
        r["attempts"][-1]["reason"] if r["attempts"] else r["error"] for r in records
    ]
    memory = [
        line.split()
        for folder in (PRIOR, DATA)
        for line in (folder / f"{model}.memory").read_text().splitlines()
    ]
    times = sorted(row["seconds"] for row in records)
    return {
        "cases": len(records),
        "calls": len(calls),
        "edit_cases": sum(
            any(a["action"] == "edit" for a in r["attempts"]) for r in records
        ),
        "diff_cases": sum(any(a["patch"] for a in r["attempts"]) for r in records),
        "first_apply": sum(
            r["attempts"][0]["git_check"] for r in records if r["attempts"]
        ),
        "final_apply": sum(r["status"] == "pending" for r in records),
        "abstain": last.count("abstained"),
        "terminal": Counter(last),
        "all_attempts": Counter(a["reason"] for a in calls),
        "prompt_tokens": sum(a["prompt_tokens"] for a in calls),
        "completion_tokens": sum(a["completion_tokens"] for a in calls),
        "tokens": sum(r["tokens"] for r in records),
        "usd": sum(r["usd"] for r in records),
        "wall_s": round(sum(times), 3),
        "median_s": statistics.median(times),
        "p95_s": times[math.ceil(0.95 * len(times)) - 1],
        "infra_errors": sum(r["status"] == "infra_error" for r in records),
        "server_rss_sample_max_mib": round(max(int(m[1]) for m in memory) / 1024, 1),
        "system_free_sample_min_pct": min(int(m[2].rstrip("%")) for m in memory),
    }


def report() -> dict:
    tasks = json.loads((PHASE / "heldout.json").read_text())["tasks"]
    if len(tasks) != 30 or len({task["case"] for task in tasks}) != 30:
        raise ValueError("Expected 30 unique tasks")
    ref = {
        r["case"]: r
        for r in rows(PHASE / "retrieval-heldout.jsonl")
        if r["arm"] == "hybrid"
    }
    before = json.loads((PRIOR / "solver.config.json").read_text())
    after = json.loads((DATA / "solver.config.json").read_text())
    if before != dict(after, cases=before["cases"], task_digest=before["task_digest"]):
        raise ValueError("Protocol changed between batches")
    results = {}
    for model in ("1.5b", "7b"):
        records = []
        for folder, spec, group in (
            (PRIOR, before, tasks[:5]),
            (DATA, after, tasks[5:]),
        ):
            if spec["cases"] != [t["case"] for t in group] or spec[
                "task_digest"
            ] != digest(group):
                raise ValueError("Manifest mismatch")
            batch = rows(folder / f"solver-{model}-hybrid.jsonl")
            for row, task in zip(batch, group, strict=True):
                original = ref[task["case"]]
                expected = {
                    "config": digest(spec),
                    "arm": "hybrid",
                    "model": model,
                    "weights": spec["models"][model]["sha256"],
                    "prompt": spec["prompt"],
                    "case": task["case"],
                    "sha": task["sha"],
                    "sample": original["sample"],
                    "statement": task["solver_sha256"],
                    "repeat": 0,
                    "top3": [loc[0] for loc in original["locations"][:3]],
                }
                if any(row.get(k) != v for k, v in expected.items()):
                    raise ValueError(f"Unpaired record for {model} {task['case']}")
                attempts = row["attempts"]
                if not attempts and row.get("error") != "no_source":
                    raise ValueError("Missing attempts")
                if (
                    len(attempts) > spec["max_calls"]
                    or any(
                        a["tokens"] != a["prompt_tokens"] + a["completion_tokens"]
                        or a["tokens"] > spec["settings"]["context"]
                        or a["completion_tokens"] > spec["settings"]["output"]
                        for a in attempts
                    )
                    or row["tokens"] != sum(a["tokens"] for a in attempts)
                ):
                    raise ValueError("Token or call budget mismatch")
                if (row["status"] == "pending") != bool(
                    attempts and attempts[-1]["git_check"]
                ):
                    raise ValueError("Patch outcome mismatch")
            if folder == DATA:
                check_trace(model, batch)
            records.extend(batch)
        results[model] = summarize(model, records)
    return results


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
