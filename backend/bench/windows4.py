"""Exploratory pre-fix line coverage, after locking file predictions."""

import json
from collections import Counter

from bench import corpus, phase2
from bench.freeze4 import ROOT, select
from bench.localize import references
from bench.replay4 import source
from retrieval import build_index, rank


def audit():
    data = corpus.dataset(offline=True)
    tasks = select(data)
    if tasks != json.loads((ROOT / "manifest.json").read_text()):
        raise ValueError("Wrong cohort")
    frozen = (ROOT / "run/predictions.jsonl").read_text().splitlines()
    counts = Counter()
    for task, line in zip(tasks, frozen, strict=True):
        row = json.loads(line)
        key = task["case"]
        raw = source(task)
        query = data[key]["problem_statement"][:16000]
        files = phase2.sample(raw, query, improved=True)
        windows = rank(build_index(files), files, query, "hybrid", limit=8)
        if (
            key != row["case"]
            or [w["path"] for w in windows] != row["predictions"]["hybrid"]
        ):
            raise ValueError("Ranking drift")
        targets = {p for p in corpus.paths(data[key]["patch"]) if p.endswith(".py")}
        group = (
            "named"
            if any(p.split("/")[-1].lower() in query.lower() for p in targets)
            else "unnamed"
        )
        counts[group] += 1
        counts[group + "_hit"] += int(any(w["path"] in targets for w in windows[:3]))
        seen = {
            (w["path"], n) for w in windows[:3] for n in range(w["start"], w["end"] + 1)
        }
        try:
            changes = references(raw, data[key]["patch"])
        except (ValueError, KeyError, UnicodeError) as error:
            yield {"case": key, "group": group, "error": str(error)}
            counts["unaligned"] += 1
            continue
        matched = len(changes & seen)
        counts["with_changes"] += int(bool(changes))
        counts["cases_with_hit"] += int(matched > 0)
        counts["lines"] += len(changes)
        counts["visible"] += matched
        yield {
            "case": key,
            "group": group,
            "lines": len(changes),
            "visible": matched,
            "locations": [[w["path"], w["start"], w["end"]] for w in windows[:3]],
        }
    yield {"totals": counts}


if __name__ == "__main__":
    for result in audit():
        print(json.dumps(result, sort_keys=True), flush=True)
