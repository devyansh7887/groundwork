"""Paired pre-fix retrieval replay. Ground truth is consulted only after ranking."""

from __future__ import annotations

import argparse
import ast
import json
import math
import platform
import resource
import sys
import warnings
from collections import Counter
from pathlib import Path
from statistics import mean
from time import perf_counter

from bench import corpus, phase2, report
from bench.audit import changed_lines
from evidence import check_all
from retrieval import build_index, rank

CONFIG = phase2.DOCS / "retrieval.config.json"
METHODS = ("keyword", "lexical", "graph")
ARMS = {
    **{method: (False, method) for method in METHODS},
    **{f"resample_{method}": (True, method) for method in METHODS},
    "hybrid": (True, "hybrid"),
}
K = 8
FAILURES = (OSError, ValueError, LookupError, RuntimeError, MemoryError, SyntaxError)
FILES = [
    "cartographer.py",
    "evidence.py",
    "ingestor.py",
    "retrieval.py",
    "bench/corpus.py",
    "bench/audit.py",
    "bench/phase2.py",
    "bench/report.py",
    "bench/phase2_retrieval.py",
]


def configuration() -> dict:
    return {
        "implementation": {
            path: corpus.digest((corpus.ROOT / "backend" / path).read_bytes())
            for path in FILES
        },
        "manifests": {
            "heldout": corpus.digest(phase2.MANIFEST.read_bytes()),
            "development": corpus.digest((corpus.DOCS / "manifest.json").read_bytes()),
        },
        "arms": {
            name: {"improved": switch, "rank": method}
            for name, (switch, method) in ARMS.items()
        },
        "ranking_limit": K,
        "context_files": 3,
        "repeats": [0],
        "model": None,
        "bootstrap_draws": report.DRAWS,
        "seed": report.SEED,
    }


def _functions(
    raw: dict[str, bytes], changed: set[tuple[str, int]]
) -> tuple[dict[str, list[tuple[int, int]]], set[tuple[str, int]], int]:
    """Independently parse pre-fix functions on changed paths, even when unsampled."""
    functions = {}
    references = set()
    failed = 0
    for path in sorted({p for p, _ in changed}):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", (SyntaxWarning, DeprecationWarning))
                tree = ast.parse(raw[path], filename="<benchmark>")
        except (KeyError, ValueError, SyntaxError, RecursionError, UnicodeError):
            failed += 1
            continue
        functions[path] = sorted(
            (
                (node.lineno, node.end_lineno or node.lineno)
                for node in ast.walk(tree)
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            ),
            key=lambda bounds: bounds[1] - bounds[0],
        )
        for p, line in changed:
            if p == path and (start := _inside(functions[path], line)):
                references.add((path, start))
    return functions, references, failed


def _inside(scopes: list[tuple[int, int]], line: int) -> int | None:
    return next((start for start, end in scopes if start <= line <= end), None)


def score(raw: dict[str, bytes], patch: str, result: dict) -> dict:
    """One issue has one vote for hits, even if many files or functions changed."""
    targets = {p for p in corpus.paths(patch) if p.endswith(".py")}
    refs = changed_lines(patch)
    funcs, changed, parse_failures = _functions(raw, refs)
    windows = result["windows"]
    rank_at = next((n for n, w in enumerate(windows, 1) if w["path"] in targets), None)
    visible = set()
    centers = set()
    quote_checks = 0
    for w in windows[:3]:
        path, start, end = w["path"], w["start"], w["end"]
        rows = raw[path].decode().replace("\r\n", "\n").replace("\r", "\n").split("\n")
        if (
            not 1 <= start <= end <= len(rows)
            or "\n".join(rows[start - 1 : end]) != w["quote"]
        ):
            raise ValueError("Not an exact pre-fix quote")
        quote_checks += 1
        visible.update((path, line) for line in range(start, end + 1))
        if focus := _inside(funcs.get(path, []), (start + end) // 2):
            centers.add((path, focus))
    return {
        "sampled": bool(targets.intersection(result["selected"])),
        "indexed": bool(targets.intersection(result["indexed"])),
        "first_rank": rank_at,
        **{f"hit{k}": rank_at is not None and rank_at <= k for k in (1, 3, 5)},
        "mrr8": 1 / rank_at if rank_at else 0,
        "function_hit": bool(centers & changed) if changed else None,
        "function_matches": len(centers & changed),
        "changed_functions": len(changed),
        "unparsed_reference_files": parse_failures,
        "line_hit": bool(visible & refs) if refs else None,
        "lines_visible": len(visible & refs),
        "reference_lines": len(refs),
        "context_lines": len(visible),
        "exact_quotes": quote_checks,
        "context_chars": sum(len(w["quote"]) for w in windows[:3]),
        "observed": sum(w["status"] == "observed" for w in windows[:3]),
        "locations": [[w["path"], w["start"], w["end"]] for w in windows],
    }


def _retrieve(
    raw: dict[str, bytes],
    query: str,
    sha: str,
    improved: bool,
    rotation: int,
) -> dict[str, dict]:
    """Share identical sampling + index time within each sampler. Rotate ranking order."""
    methods = [name for name, (sample, _) in ARMS.items() if sample == improved]
    begin = perf_counter()
    try:
        files = phase2.sample(raw, query, improved=improved)
        index = build_index(files)
    except FAILURES as exc:
        return {name: {"error": type(exc).__name__} for name in methods}
    mapped = perf_counter() - begin
    sample_hash = corpus.digest(files)
    results = {}
    shift = rotation % len(methods)
    for name in methods[shift:] + methods[:shift]:
        start = perf_counter()
        try:
            windows = rank(index, files, query, ARMS[name][1], limit=K)
            items = [
                dict(w, sha=sha, kind="definition" if w["symbol"] else "excerpt")
                for w in windows
            ]
            checked = check_all(files, index, sha, items)
            elapsed = perf_counter() - start
            results[name] = {
                "selected": set(files),
                "indexed": set(index["files"]),
                "windows": checked,
                "sample": sample_hash,
                "n_selected": len(files),
                "n_indexed": len(index["files"]),
                "map_s": round(mapped, 6),
                "rank_check_s": round(elapsed, 6),
                "seconds": round(mapped + elapsed, 6),
            }
        except FAILURES as exc:
            results[name] = {"error": type(exc).__name__}
    return results


def _run_task(task: dict, data: dict[str, dict], n: int, archived: dict) -> list[dict]:
    case = task["case"]
    try:
        query, raw = phase2.inputs(task, offline=True)
        arms = {}
        for improved in (bool(n % 2), n % 2 == 0):
            arms.update(_retrieve(raw, query, task["sha"], improved, n))
    except FAILURES as exc:
        arms = {arm: {"error": type(exc).__name__} for arm in ARMS}
    rows = []
    for name, result in arms.items():
        row = {"case": case, "sha": task["sha"], "repeat": 0, "arm": name}
        rows.append(row)
        if "error" in result:
            row.update(status="infra_error", error=result["error"])
            continue
        try:
            metrics = score(raw, data[case]["patch"], result)
            if archived and name in METHODS:
                old = archived[case, name]
                if result["sample"] != old["sample"] or old["top3"] != [
                    w["path"] for w in result["windows"][:3]
                ]:
                    raise ValueError("Historical replay mismatch")
            row.update(
                status="complete",
                **metrics,
                **{
                    k: v
                    for k, v in result.items()
                    if k not in {"windows", "selected", "indexed"}
                },
            )
        except FAILURES as exc:
            row.update(status="infra_error", error=type(exc).__name__)
    return rows


def _hits(rows: list[dict], key: str) -> dict:
    values = [r[key] for r in rows if r.get(key) is not None]
    n = len(values)
    result = {"hits": sum(values), "n": n, "wilson95": None}
    if n:
        p, z = mean(values), 1.96
        center = (p + z * z / (2 * n)) / (1 + z * z / n)
        margin = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / (1 + z * z / n)
        result["wilson95"] = [round(center - margin, 5), round(center + margin, 5)]
    return result


def summarize(rows: list[dict], tasks: list[dict]) -> dict:
    expected = {(t["case"], arm) for t in tasks for arm in ARMS}
    if len(rows) != len(expected) or {(r["case"], r["arm"]) for r in rows} != expected:
        raise ValueError("Incomplete or duplicate assignment")
    summaries = {}
    for arm in ARMS:
        assigned = [r for r in rows if r["arm"] == arm]
        valid = [r for r in assigned if r["status"] == "complete"]
        summaries[arm] = {
            "status": dict(Counter(row["status"] for row in assigned)),
            **{
                key: _hits(valid, key)
                for key in (
                    "sampled",
                    "indexed",
                    "hit1",
                    "hit3",
                    "hit5",
                    "function_hit",
                    "line_hit",
                )
            },
            "mrr8": round(mean(r["mrr8"] for r in valid), 5) if valid else None,
            **{
                key: sum(r[key] for r in valid)
                for key in (
                    "function_matches",
                    "changed_functions",
                    "unparsed_reference_files",
                    "lines_visible",
                    "reference_lines",
                    "context_lines",
                    "exact_quotes",
                    "observed",
                )
            },
            **{
                key: report.timing(valid, key)
                for key in ("seconds", "rank_check_s", "context_chars")
            },
        }
    pairs = [("hybrid", arm) for arm in ARMS if arm != "hybrid"]
    pairs += [
        ("graph", "lexical"),
        ("resample_graph", "resample_lexical"),
        ("resample_lexical", "lexical"),
    ]
    return {
        "arms": summaries,
        "paired": {
            f"{a}-{b}": {
                k: report.compare(rows, a, b, k)
                for k in ("hit3", "function_hit", "line_hit")
            }
            for a, b in pairs
        },
    }


def _save(path: Path, data: dict) -> None:
    with path.open("x") as handle:
        json.dump(data, handle, indent=2)
        handle.write("\n")


def run(split: str, output: Path) -> None:
    config = configuration()
    if config != json.loads(CONFIG.read_text()):
        raise ValueError("Retrieval configuration differs from frozen run")
    historical, data = corpus.manifest(offline=True)
    archived = {}
    if split == "development":
        tasks = [t for t in historical if t["split"] == "locked"]
        methods = {"baseline": "keyword", "groundwork": "graph", "no_graph": "lexical"}
        for line in (corpus.DOCS / "locked.jsonl").read_text().splitlines():
            record = json.loads(line)
            archived[record["case"], methods[record["arm"]]] = record
    else:
        tasks = phase2.load_tasks()
    output.mkdir(exist_ok=True, parents=True)
    rows = []
    filename = f"retrieval-{split}"
    with (output / (filename + ".jsonl")).open("x") as handle:
        for n, task in enumerate(tasks):
            for row in _run_task(task, data, n, archived):
                row["config"] = corpus.digest(config)
                rows.append(row)
                print(json.dumps(row, sort_keys=True), file=handle, flush=True)
    results = summarize(rows, tasks)
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    results.update(
        python=platform.python_version(),
        os=sys.platform,
        arch=platform.machine(),
        process_peak_mib=round(
            rss / (1024**2 if sys.platform == "darwin" else 1024), 2
        ),
        config=corpus.digest(config),
        rows_sha256=corpus.digest((output / (filename + ".jsonl")).read_bytes()),
    )
    _save(output / (filename + ".report.json"), results)
    print(split, len(rows), dict(Counter(row["status"] for row in rows)))
    if any(row["status"] != "complete" for row in rows):
        raise SystemExit(2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "development", "heldout"))
    parser.add_argument("--output", type=Path, default=corpus.CACHE / "phase2")
    args = parser.parse_args()
    if args.action == "freeze":
        _save(CONFIG, configuration())
        print("Frozen", corpus.digest(configuration()))
    else:
        run(args.action, args.output)
