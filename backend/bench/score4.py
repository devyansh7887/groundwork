"""Grade frozen predictions after all blind ranks have been persisted."""

import argparse
import json
import math
import random
import statistics
from pathlib import Path

from bench import corpus
from bench.freeze4 import COUNTS, ROOT, select
from bench.replay4 import ARMS


def hit(rank, k):
    return int(rank is not None and rank <= k)


def compare(a, b):
    if not a or len(a) != len(b):
        raise ValueError("Unequal or empty pairs")
    diff = [hit(x, 3) - hit(y, 3) for x, y in zip(a, b, strict=True)]
    n = len(diff)
    rng = random.Random(2404)
    draws = sorted(sum(rng.choices(diff, k=n)) for _ in range(10000))
    return {
        "wins": diff.count(1),
        "losses": diff.count(-1),
        "delta_pp": round(100 * sum(diff) / n, 3),
        "interval_pp": [round(draws[i] * 100 / n, 3) for i in [249, 9749]],
    }


def metrics(ranks):
    return {
        **{f"hit{k}": sum(hit(r, k) for r in ranks) for k in (1, 3, 5)},
        "mrr8": round(statistics.mean(1 / r if r else 0 for r in ranks), 6),
    }


def grade(tasks, rows, labels):
    if (
        not tasks
        or [t["case"] for t in tasks] != [r["case"] for r in rows]
        or len(labels) != len(rows)
    ):
        raise ValueError("Missing, repeated or reordered tasks")
    result = {
        "n": len(rows),
        "errors": [],
        "sample_hits": 0,
        "no_python_target": 0,
        "scores": {},
        "by_repo": {},
    }
    ranks = {arm: [] for arm in ARMS}
    times = {arm: [] for arm in ARMS}
    for t, row in zip(tasks, rows, strict=True):
        case = t["case"]
        targets = set(labels[case])
        result["no_python_target"] += int(not targets)
        failed = "error" in row
        if failed:
            result["errors"].append(case)
        else:
            if set(row["predictions"]) != set(ARMS):
                raise ValueError("Incomplete arm list")
            result["sample_hits"] += int(bool(targets.intersection(row["sample"])))
        for arm in ARMS:
            paths = [] if failed else row["predictions"][arm]
            if (
                len(paths) > 8
                or len(set(paths)) != len(paths)
                or (arm != "full_bm25" and set(paths).difference(row.get("sample", [])))
            ):
                raise ValueError("Invalid prediction list")
            ranks[arm].append(
                next((k for k, p in enumerate(paths, 1) if p in targets), None)
            )
            if not failed:
                elapsed = row["ms"][arm]
                if not math.isfinite(elapsed) or elapsed < 0:
                    raise ValueError("Invalid timing")
                times[arm].append(elapsed)
    for arm, values in ranks.items():
        scores = metrics(values)
        if times[arm]:
            scores["median_ms"] = round(statistics.median(times[arm]), 3)
            scores["p95_ms"] = sorted(times[arm])[math.ceil(0.95 * len(times[arm])) - 1]
        if arm != "hybrid":
            scores["hybrid_minus_arm"] = compare(ranks["hybrid"], values)
        result["scores"][arm] = scores
    for repo in COUNTS:
        idx = [i for i, t in enumerate(tasks) if t["repo"] == repo]
        if idx:
            result["by_repo"][repo] = {
                a: metrics([r[i] for i in idx]) for a, r in ranks.items()
            }
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path, nargs="?", default=ROOT / "run")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--from-dataset", action="store_true")
    args = parser.parse_args()
    tasks = json.loads((ROOT / "manifest.json").read_text())
    base = args.directory
    if not (base / "usage.json").is_file():
        raise ValueError("Wait for completed run")
    rows = list(map(json.loads, (base / "predictions.jsonl").read_text().splitlines()))
    if args.from_dataset:
        data = corpus.dataset(offline=True)
        if tasks != select(data):
            raise ValueError("Task drift")
        labels = {
            t["case"]: sorted(
                {p for p in corpus.paths(data[t["case"]]["patch"]) if p.endswith(".py")}
            )
            for t in tasks
        }
    else:
        labels = json.loads((ROOT / "run/targets.json").read_text())
    report = grade(tasks, rows, labels)
    for name, obj in [("targets", labels), ("summary", report)]:
        path = base / (name + ".json")
        if args.write:
            with path.open("x") as f:
                f.write(json.dumps(obj, indent=2) + "\n")
        elif obj != json.loads(path.read_text()):
            raise ValueError("Drift: " + name)
    print(json.dumps(report["scores"], indent=2))


if __name__ == "__main__":
    main()
