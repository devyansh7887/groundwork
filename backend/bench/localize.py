"""Offline audit of the archived hybrid windows. Never import target sources."""

from __future__ import annotations

import ast
import json
import re
import warnings
from collections import Counter
from time import perf_counter

from bench import corpus, phase2
from evidence import check_all
from localize import refine
from retrieval import build_index, lines, rank

Location = tuple[str, int]


def references(
    raw: dict[str, bytes],
    patch: str,
    *,
    align: bool = True,
    shifts: Counter[int] | None = None,
) -> set[Location]:
    """Check hunk lengths and every old Python line against the base snapshot."""
    result: set[Location] = set()
    for section in re.split(r"(?m)^diff --git ", patch)[1:]:
        path = section.partition(" ")[0].removeprefix("a/")
        if not path.endswith(".py"):
            continue
        for hunk in re.split(r"(?m)^@@ -", section)[1:]:
            header, _, body = hunk.partition("\n")
            counts = header.split()[0].split(",")
            start = int(counts[0])
            size = int(counts[1]) if len(counts) > 1 else 1
            old = [s for s in body.split("\n") if s.startswith((" ", "-"))]
            if len(old) != size:
                raise ValueError("Wrong hunk length")
            if not size:
                continue
            rows = lines(raw[path].decode())
            expected = [s[1:].removesuffix("\r") for s in old]
            if start < 1:
                raise ValueError("Invalid old line")
            if align and rows[start - 1 : start - 1 + size] != expected:
                offsets = [
                    i + 1
                    for i, x in enumerate(rows)
                    if x == expected[0] and rows[i : i + size] == expected
                ]
                if len(offsets) != 1:
                    raise ValueError("Ambiguous or missing hunk")
                if shifts is not None:
                    shifts[offsets[0] - start] += 1
                start = offsets[0]
            for n, row in enumerate(old, start):
                if row.startswith("-"):
                    result.add((path, n))
    return result


def owners(source: bytes) -> dict[int, int]:
    """Assign inner definitions last. Match the original def-to-end convention."""
    owner: dict[int, int] = {}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", (SyntaxWarning, DeprecationWarning))
        tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for n in range(node.lineno, (node.end_lineno or node.lineno) + 1):
                owner[n] = node.lineno
    return owner


def measure(
    raw: dict[str, bytes],
    patch: str,
    locations: list,
    *,
    align: bool = True,
    shifts: Counter[int] | None = None,
) -> dict[str, int]:
    refs = references(raw, patch, align=align, shifts=shifts)
    scopes = {p: owners(raw[p]) for p in {path for path, _ in refs}}
    visible = set()
    centers = set()
    paths = set()
    for path, start, end in locations[:3]:
        if not 1 <= start <= end <= len(lines(raw[path].decode())):
            raise ValueError("Invalid archived range")
        paths.add(path)
        visible.update((path, n) for n in range(start, end + 1))
        centers.add((path, (start + end) // 2))

    def functions(points: set[Location]) -> set[Location]:
        return {(p, scopes[p][n]) for p, n in points if p in scopes and n in scopes[p]}

    changed = functions(refs)
    matches = functions(centers) & changed
    return {
        "cases": 1,
        "without_old_python_lines": int(not refs),
        "outside_function_lines": sum(n not in scopes[p] for p, n in refs),
        "reference_lines": len(refs),
        "lines_visible": len(visible & refs),
        "line_issues": int(bool(visible & refs)),
        "changed_functions": len(changed),
        "in_top_three_files": sum(p in paths for p, n in changed),
        "touched_functions": len(functions(visible) & changed),
        "function_matches": len(matches),
        "function_issues": int(bool(matches)),
        "eligible_function_issues": int(bool(changed)),
        "midpoint_without_changed_line": int(bool(matches) and not visible & refs),
        "context_lines": len(visible),
    }


def archive(split: str) -> dict[str, dict]:
    path = phase2.DOCS / f"retrieval-{split}.jsonl"
    rows = [
        r
        for r in map(json.loads, path.read_text().splitlines())
        if r["arm"] == "hybrid"
    ]
    records = {r["case"]: r for r in rows}
    if len(records) != 30 or len(rows) != 30:
        raise ValueError("Invalid assignments")
    return records


def audit() -> None:
    historical, data = corpus.manifest(offline=True)
    for split, tasks in [
        ("development", [t for t in historical if t["split"] == "locked"]),
        ("heldout", phase2.load_tasks()),
    ]:
        totals: Counter[str] = Counter()
        aligned: Counter[str] = Counter()
        archived = archive(split)
        for task in tasks:
            row = archived[task["case"]]
            _, raw = phase2.inputs(task, offline=True)
            metrics = measure(
                raw, data[task["case"]]["patch"], row["locations"], align=False
            )
            shifts: Counter[int] = Counter()
            aligned.update(
                measure(
                    raw, data[task["case"]]["patch"], row["locations"], shifts=shifts
                )
            )
            if shifts:
                print(split, "hunks by offset", dict(shifts))
            keys = (
                "function_matches",
                "changed_functions",
                "lines_visible",
                "reference_lines",
                "context_lines",
            )
            if (
                row["sha"] != task["sha"]
                or row["status"] != "complete"
                or any(row[k] != metrics[k] for k in keys)
                or row["function_hit"]
                != (
                    bool(metrics["function_issues"])
                    if metrics["changed_functions"]
                    else None
                )
                or row["line_hit"]
                != (
                    bool(metrics["line_issues"]) if metrics["reference_lines"] else None
                )
            ):
                raise ValueError("Hybrid measurement mismatch")
            totals.update(metrics)
        print(split, dict(totals), dict(aligned))


def development() -> None:
    historical, data = corpus.manifest(offline=True)
    archived = archive("development")
    totals: Counter[str] = Counter()
    seconds = 0.0
    for task in historical:
        if task["split"] != "locked":
            continue
        row = archived[task["case"]]
        query, raw = phase2.inputs(task, offline=True)
        files = phase2.sample(raw, query, improved=True)
        index = build_index(files)
        baseline = rank(index, files, query, "hybrid")
        before = perf_counter()
        candidate = refine(files, index, baseline)
        seconds += perf_counter() - before
        if [[w["path"], w["start"], w["end"]] for w in baseline] != row["locations"]:
            raise ValueError("Replay differs")
        items = [
            dict(w, sha=task["sha"], kind="definition" if w["symbol"] else "excerpt")
            for w in candidate[:3]
        ]
        checked = check_all(files, index, task["sha"], items)
        if any(w["status"] != "observed" for w in checked):
            raise ValueError("Unverified quote")
        patch = data[task["case"]]["patch"]
        metrics = measure(
            raw, patch, [[w["path"], w["start"], w["end"]] for w in checked]
        )
        totals.update(metrics)
        if candidate[:3] != baseline[:3]:
            print(
                task["case"],
                {k: v - row[k] for k, v in metrics.items() if k in row and v != row[k]},
            )
    print("candidate", dict(totals), seconds)


if __name__ == "__main__":
    audit()
    development()
