"""Post-run evidence audit. This command never changes a frozen run or reranks a case."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from bench import corpus, phase2, report
from bench.audit import changed_lines
from bench.phase2_retrieval import (
    ARMS,
    CONFIG,
    METHODS,
    configuration,
    score,
    summarize,
)


def _validate(rows: list[dict], tasks: list[dict], config_hash: str) -> None:
    expected = {(t["case"], t["sha"], arm, 0) for arm in ARMS for t in tasks}
    keys = {(r["case"], r["sha"], r["arm"], r["repeat"]) for r in rows}
    if keys != expected or len(keys) != len(rows):
        raise ValueError("Missing, unexpected or duplicate assignment")
    if any(r["config"] != config_hash for r in rows):
        raise ValueError("Mixed configurations")


def _check_row(
    row: dict, raw: dict[str, bytes], files: dict[str, str], patch: str
) -> Counter:
    locations = row["locations"]
    ranked = [path for path, _, _ in locations]
    if len(set(ranked)) != len(ranked) or row["sample"] != corpus.digest(files):
        raise ValueError("Duplicate path or modified sample")
    windows = []
    for path, start, end in locations:
        lines = files[path].replace("\r\n", "\n").replace("\r", "\n").split("\n")
        if not 1 <= start <= end <= len(lines) or end - start >= 40:
            raise ValueError("Out-of-bounds window")
        quote = "\n".join(lines[start - 1 : end])
        if len(quote) > 6000:
            raise ValueError("Oversize quote")
        windows.append(
            {"path": path, "start": start, "end": end, "quote": quote, "status": None}
        )
    replay = score(
        raw, patch, {"selected": files, "indexed": set(), "windows": windows}
    )
    # Recorded ranges cannot prove symbol uniqueness or the contents of the parsed index.
    if any(row[k] != v for k, v in replay.items() if k not in {"indexed", "observed"}):
        raise ValueError("Metric mismatch")
    losses = Counter()
    for path, line in changed_lines(patch):
        if path not in files:
            losses["unsampled"] += 1
        elif path not in ranked[:3]:
            losses["outside_top3"] += 1
        elif any(p == path and start <= line <= end for p, start, end in locations[:3]):
            losses["visible"] += 1
        else:
            losses["outside_window"] += 1
    if losses["visible"] != row["lines_visible"]:
        raise ValueError("Changed-line replay mismatch")
    return losses


def audit(split: str, directory: Path) -> dict:
    config = configuration()
    if config != json.loads(CONFIG.read_text()):
        raise ValueError("Implementation or manifest changed")
    candidates, data = corpus.manifest(offline=True)
    tasks = (
        phase2.load_tasks()
        if split == "heldout"
        else [t for t in candidates if t["split"] == "locked"]
    )
    stem = directory / f"retrieval-{split}"
    raw_rows = stem.with_suffix(".jsonl").read_bytes()
    saved = json.loads(stem.with_suffix(".report.json").read_bytes())
    rows = [json.loads(line) for line in raw_rows.splitlines()]
    _validate(rows, tasks, corpus.digest(config))
    if saved["config"] != corpus.digest(config) or saved[
        "rows_sha256"
    ] != corpus.digest(raw_rows):
        raise ValueError("Wrong result binding")
    # The JSON writer converts integer percentile keys to strings.
    expected = json.loads(json.dumps(summarize(rows, tasks), allow_nan=False))
    if corpus.digest({key: saved[key] for key in expected}) != corpus.digest(expected):
        raise ValueError("Aggregate mismatch")
    history = {}
    if split == "development":
        history = {
            (r["case"], r["arm"]): r
            for r in json.loads((corpus.DOCS / "locked.audit.json").read_text())["rows"]
        }
    losses = {arm: Counter() for arm in ARMS}
    checked = 0
    for task in tasks:
        query, raw = phase2.inputs(task, offline=True)
        files = {
            mode: phase2.sample(raw, query, improved=mode) for mode in (True, False)
        }
        case = task["case"]
        for row in rows:
            if row["case"] != case or row["status"] != "complete":
                continue
            arm = row["arm"]
            losses[arm].update(
                _check_row(row, raw, files[ARMS[arm][0]], data[case]["patch"])
            )
            if history and arm in METHODS:
                name = {
                    "keyword": "baseline",
                    "lexical": "no_graph",
                    "graph": "groundwork",
                }[arm]
                old = history[case, name]
                if (row["lines_visible"], row["reference_lines"]) != (
                    old["visible"],
                    old["references"],
                ):
                    raise ValueError("Archived evidence mismatch")
            checked += 1
    return {
        "checked": checked,
        "unavailable": len(rows) - checked,
        "changed_lines_by_stage": losses,
        "exploratory_hybrid_vs_lexical": {
            key: report.compare(rows, "hybrid", "lexical", key)
            for key in ("hit1", "sampled")
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=phase2.DOCS)
    args = parser.parse_args()
    print(
        json.dumps(
            {
                split: audit(split, args.directory)
                for split in ("development", "heldout")
            },
            indent=2,
        )
    )
