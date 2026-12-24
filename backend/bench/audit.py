"""Replay historical evidence against original archive bytes and accepted change locations."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from analysis_contract import score_claims
from bench.adjudicate import require
from bench.corpus import DOCS, digest, manifest, snapshot
from bench.run import select_sources
from pipeline import windows
from retrieval import build_index


def changed_lines(diff: str) -> set[tuple[str, int]]:
    """Each deleted/replaced pre-fix line is a separate reference. Insertions add none."""
    references = set()
    path = ""
    line = 0
    for row in diff.split("\n"):
        if row.startswith("diff --git "):
            path = row.split()[2][2:]
            line = 0
        elif m := re.match(r"^@@ -(\d+)", row):
            line = int(m[1])
        elif line and row.startswith((" ", "-")):
            if row.startswith("-") and path.endswith(".py"):
                references.add((path, line))
            line += 1
    return references


def inspect(items: list[dict], raw: dict[str, bytes], sha: str, diff: str) -> dict:
    labels = []
    locations = set()
    for item in items:
        path = item["path"]
        if item["sha"] != sha or path not in raw or item["status"] != "observed":
            labels.append("insufficient")
            continue
        start, end = item["start"], item["end"]
        lines = raw[path].decode("utf8").replace("\r\n", "\n").split("\n")
        if (
            not 1 <= start <= end <= len(lines)
            or "\n".join(lines[start - 1 : end]) != item["quote"]
        ):
            labels.append("contradicted")
            continue
        labels.append("supported")
        locations.update((path, i) for i in range(start, end + 1))
    references = changed_lines(diff)
    return {
        "quotes": dict(Counter(labels)),
        "visible": len(locations & references),
        "references": len(references),
    }


def audit(split: str, attempts: Path, *, offline: bool) -> list[dict]:
    tasks, data = manifest(offline=offline)
    spec = json.loads((DOCS / "manifest.json").read_text())
    runs = {
        (row["case"], row["arm"]): row
        for row in map(json.loads, attempts.read_text().splitlines())
    }
    rows = []
    for task in tasks:
        if task["split"] != split:
            continue
        case = task["case"]
        record = data[case]
        query = record["problem_statement"]
        raw = snapshot(task, offline=offline)
        sources = select_sources(raw, query)
        index = build_index(sources)
        for arm, method in spec["arms"].items():
            top = windows(sources, index, query, task["sha"], method)[:3]
            expected = runs[case, arm]
            require(
                digest(sources) == expected["sample"]
                and expected["sha"] == task["sha"]
                and [w["path"] for w in top] == expected["top3"],
                "replay mismatch",
            )
            rows.append(
                {
                    "case": case,
                    "arm": arm,
                    **inspect(top, raw, task["sha"], record["patch"]),
                }
            )
    return rows


def totals(rows: list[dict]) -> dict:
    result = {}
    for arm in sorted({row["arm"] for row in rows}):
        group = [r for r in rows if r["arm"] == arm]
        counts = sum((Counter(row["quotes"]) for row in group), Counter())
        labels = list(counts.elements())
        visible, references = (
            sum(row[key] for row in group) for key in ("visible", "references")
        )
        scores = score_claims(visible, references, len(labels), labels)
        result[arm] = {
            "quote_labels": dict(counts),
            "literal_precision_pct": scores["precision"],
            "changed_lines_visible": visible,
            "changed_lines": references,
            "changed_line_coverage_pct": scores["coverage"],
        }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=["pilot", "locked"])
    parser.add_argument("attempts", type=Path)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    result = audit(args.split, args.attempts, offline=args.offline)
    print(json.dumps({"summary": totals(result), "rows": result}, indent=2))
