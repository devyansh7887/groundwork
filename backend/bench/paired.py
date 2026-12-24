"""Summarize two attempts per case. No provider or repository execution."""
import json
import math
import sys
from collections import Counter
from pathlib import Path


def summarize(case_ids, rows):
    if not case_ids or len(case_ids) != len(set(case_ids)):
        raise ValueError("Require a nonempty frozen list of distinct case IDs")
    runs = {}
    for row in rows:
        key = (row["case"], row["arm"])
        if key in runs or key[0] not in case_ids or key[1] not in ("baseline", "groundwork"):
            raise ValueError(f"Unexpected or duplicate attempt {key}")
        if row["status"] not in ("solved", "wrong", "timeout", "no_patch", "infra_error"):
            raise ValueError("Unknown status")
        if row["status"] == "solved" and not all(
            row.get(field) is True for field in ("reproduced", "applies", "fixed", "suite_clean")
        ):
            raise ValueError("Solved requires all independent checks")
        for field in ("seconds", "usd"):
            x = row.get(field)
            if x is not None and (type(x) not in (int, float) or not math.isfinite(x) or x < 0):
                raise ValueError(field)
        runs[key] = row
    report = {}
    wins = losses = 0
    for arm in ("baseline", "groundwork"):
        group = [runs.get((case, arm), {"status": "missing"}) for case in case_ids]
        counts = Counter(item["status"] for item in group)
        seconds = sorted(item["seconds"] for item in group if item.get("seconds") is not None)
        costs = [item["usd"] for item in group if item.get("usd") is not None]
        solved = counts["solved"]
        report[arm] = {
            "counts": dict(counts), "assigned": len(group),
            "solved_fraction": solved / len(group),
            "timed_attempts": len(seconds),
            "priced_attempts": len(costs),
            "p50_s": seconds[math.ceil(.50 * len(seconds))-1] if seconds else None,
            "p95_s": seconds[math.ceil(.95 * len(seconds))-1] if seconds else None,
            "usd_per_solve": sum(costs)/solved if solved and len(costs) == len(group) else None,
        }
    paired = 0
    for case in case_ids:
        a, b = [runs.get((case, arm), {}).get("status") for arm in ("baseline", "groundwork")]
        if None in (a, b) or "infra_error" in (a, b):
            continue
        paired += 1
        wins += a != "solved" and b == "solved"
        losses += a == "solved" and b != "solved"
    report.update(paired=paired, excluded_pairs=len(case_ids)-paired, wins=wins, losses=losses,
                  paired_delta=(wins-losses)/paired if paired else None)
    return report


if __name__ == "__main__":
    ids, attempts = map(Path, sys.argv[1:])
    result = summarize(json.loads(ids.read_text()),
                       [json.loads(line) for line in attempts.read_text().splitlines() if line.strip()])
    print(json.dumps(result, indent=2))
    sys.exit(2 if result["excluded_pairs"] else 0)
