"""Reopen every generated artifact against pre-fix bytes. No model or repository execution."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from bench.adjudicate import HASH, require
from bench.audit import changed_lines
from bench.corpus import CACHE, DOCS, applies, digest, manifest, paths, snapshot
from bench.report import join
from bench.run import select_sources
from contribution_drafter import eligible, model_input
from evidence import check_all
from retrieval import build_index, rank


def recheck(
    key: str, folder: Path, sources: dict[str, bytes], permitted: list[str]
) -> tuple[str, bool]:
    require(HASH.fullmatch(key) is not None, "bad patch hash")
    file = folder / (key + ".patch")
    require(
        not file.is_symlink() and file.stat().st_size <= 65536, "invalid patch file"
    )
    raw = file.read_bytes()
    require(digest(raw) == key, "patch content mismatch")
    patch = raw.decode("utf8")
    match = re.match(r"--- a/(\S+)\n\+\+\+ b/\1\n@@ ", patch)
    require(
        match is not None and patch.count("\n--- ") == 0 and "\ndiff " not in patch,
        "unexpected patch header",
    )
    name = match[1]
    require(
        eligible(name) and name in permitted and name in sources, "out-of-scope patch"
    )
    return name, applies(sources, f"diff --git a/{name} b/{name}\n" + patch)


def overlaps(path: str, patch: bytes, key: str, reference: str) -> bool:
    """Exploratory only. A matching old line cannot establish a behavioural fix."""
    require(digest(patch) == key, "patch content mismatch")
    diff = f"diff --git a/{path} b/{path}\n" + patch.decode("utf8")
    return bool(changed_lines(diff) & changed_lines(reference))


def replay(split: str, attempts: Path, *, lines: bool = False) -> dict:
    tasks, records = manifest(offline=True)
    spec = json.loads((DOCS / "manifest.json").read_text())
    config = json.loads(attempts.with_suffix(".config.json").read_text())
    require(bool(config.get("model")), "expected model attempts")
    rows = join(
        spec,
        split,
        [json.loads(s) for s in attempts.read_text().splitlines()],
        config,
        records,
    )
    checks = []
    for task in tasks:
        if task["split"] != split:
            continue
        case = task["case"]
        query = records[case]["problem_statement"]
        raw = snapshot(task, offline=True)
        files = select_sources(raw, query)
        index = build_index(files)
        targets = set(paths(records[case]["patch"]))
        for row in (x for x in rows if x["case"] == case):
            arm = row["arm"]
            require(
                "sample" in row and digest(files) == row["sample"],
                "replay requires complete source records",
            )
            windows = rank(
                index, files, query, spec["arms"][arm], limit=spec["ranking_limit"]
            )
            require([w["path"] for w in windows[:3]] == row["top3"], "ranking mismatch")
            if not any(a.get("patch") for a in row.get("attempts", [])):
                continue
            items = [
                dict(
                    w,
                    sha=task["sha"],
                    kind="definition" if w.get("symbol") else "excerpt",
                )
                for w in windows
            ]
            checked = check_all(files, index, task["sha"], items)
            payload = model_input(checked, {"title": "", "body": ""})
            permitted = [w["path"] for w in payload["sources"]]
            for i, attempt in enumerate(row.get("attempts", [])):
                if key := attempt.get("patch"):
                    path, ok = recheck(key, CACHE / "drafts", raw, permitted)
                    checks.append(
                        {
                            "case": case,
                            "arm": arm,
                            "repeat": row["repeat"],
                            "attempt": i + 1,
                            "patch": key,
                            "applies": ok,
                            "accepted_path": path in targets,
                        }
                    )
                    if lines:
                        patch = (CACHE / "drafts" / (key + ".patch")).read_bytes()
                        checks[-1]["accepted_line"] = overlaps(
                            path, patch, key, records[case]["patch"]
                        )
    summary = {}
    for arm in spec["arms"]:
        assigned = [r for r in rows if r["arm"] == arm]
        successful = [r for r in checks if r["arm"] == arm and r["applies"]]
        failed = Counter(
            a.get("reason") or "invalid"
            for r in assigned
            for a in r.get("attempts", [])
            if a.get("error")
        )
        summary[arm] = {
            "assigned": len(assigned),
            "first_applied": sum(r["attempt"] == 1 for r in successful),
            "repaired_applied": sum(r["attempt"] > 1 for r in successful),
            "applied_assignments": len({(r["case"], r["repeat"]) for r in successful}),
            "applied_on_accepted_path": sum(r["accepted_path"] for r in successful),
            "failed_proposals": dict(failed),
        }
        if lines:
            summary[arm]["applied_on_accepted_line"] = len(
                {(r["case"], r["repeat"]) for r in successful if r["accepted_line"]}
            )
    return {"summary": summary, "checks": checks}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=["pilot", "locked"])
    parser.add_argument("attempts", type=Path)
    parser.add_argument(
        "--lines", action="store_true", help="include pre-fix line overlap"
    )
    args = parser.parse_args()
    print(json.dumps(replay(args.split, args.attempts, lines=args.lines), indent=2))
