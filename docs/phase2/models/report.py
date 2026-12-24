"""Check pairing against the frozen retrieval evidence and summarize one completed run."""

import hashlib
import json
import statistics
import sys
from collections import Counter
from pathlib import Path


def rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines()]


def report(directory: Path) -> dict:
    config = json.loads((directory / "solver.config.json").read_text())
    key = hashlib.sha256(
        json.dumps(config, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    phase = Path(__file__).resolve().parent.parent
    tasks = json.loads((phase / "heldout.json").read_text())["tasks"][:5]
    if config["cases"] != [task["case"] for task in tasks]:
        raise ValueError("Expected first five heldout cases")
    reference = {
        r["case"]: r
        for r in rows(phase / "retrieval-heldout.jsonl")
        if r["arm"] == "hybrid"
    }
    results = {}
    for model in ("1.5b", "7b"):
        data = rows(directory / f"solver-{model}-hybrid.jsonl")
        for task, row in zip(tasks, data, strict=True):
            original = reference[task["case"]]
            expected = {
                "config": key,
                "model": model,
                "arm": "hybrid",
                "weights": config["models"][model]["sha256"],
                "case": task["case"],
                "sha": task["sha"],
                "sample": original["sample"],
                "statement": task["solver_sha256"],
                "top3": [loc[0] for loc in original["locations"][:3]],
            }
            if any(row.get(k) != value for k, value in expected.items()):
                raise ValueError(f"Unpaired inputs for {model} {task['case']}")
            if (
                row["status"] == "infra_error"
                or not row["attempts"]
                or row["tokens"] is None
            ):
                raise ValueError(f"Incomplete measurements for {model} {task['case']}")
            if (
                sum(
                    a["prompt_tokens"] + a["completion_tokens"] for a in row["attempts"]
                )
                != row["tokens"]
            ):
                raise ValueError("Token total mismatch")
        calls = [a for row in data for a in row["attempts"]]
        last = [row["attempts"][-1] for row in data]
        memory = [
            line.split()
            for line in (directory / f"{model}.memory").read_text().splitlines()
        ]
        results[model] = {
            "cases": len(data),
            "calls": len(calls),
            "edit_cases": sum(
                any(a["action"] == "edit" for a in row["attempts"]) for row in data
            ),
            "diff_cases": sum(any(a["patch"] for a in row["attempts"]) for row in data),
            "first_apply": sum(row["attempts"][0]["git_check"] for row in data),
            "final_apply": sum(a["git_check"] for a in last),
            "abstain": sum(a["reason"] == "abstained" for a in last),
            "terminal": Counter(a["reason"] for a in last),
            "all_attempts": Counter(a["reason"] for a in calls),
            "prompt_tokens": sum(a["prompt_tokens"] for a in calls),
            "completion_tokens": sum(a["completion_tokens"] for a in calls),
            "tokens": sum(r["tokens"] for r in data),
            "usd": sum(r["usd"] for r in data),
            "wall_s": round(sum(r["seconds"] for r in data), 3),
            "median_s": statistics.median(r["seconds"] for r in data),
            "server_rss_sample_max_mib": round(
                max(int(m[1]) for m in memory) / 1024, 1
            ),
            "system_free_sample_min_pct": min(int(m[2].rstrip("%")) for m in memory),
        }
    return results


if __name__ == "__main__":
    print(json.dumps(report(Path(sys.argv[1])), indent=2))
