"""Reopen private draft bytes only after inference. Never execute target code."""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "backend"))

from bench import corpus, phase2, recheck
from bench.audit import changed_lines


def verify() -> list[dict]:
    tasks = phase2.load_tasks(offline=True)[5:]
    dataset = corpus.dataset(offline=True)
    drafts = corpus.CACHE / "drafts"
    checked = []
    for model in ("1.5b", "7b"):
        path = HERE / "data" / f"solver-{model}-hybrid.jsonl"
        for task, line in zip(tasks, path.read_text().splitlines(), strict=True):
            row = json.loads(line)
            if row["case"] != task["case"] or row["sha"] != task["sha"]:
                raise ValueError("Unpaired draft")
            for attempt in row["attempts"]:
                if not (key := attempt["patch"]):
                    continue
                statement, raw = phase2.inputs(task, offline=True)
                files = phase2.sample(raw, statement, improved=True)
                if corpus.digest(files) != row["sample"]:
                    raise ValueError("Sampling changed")
                name, ok = recheck.recheck(key, drafts, raw, list(files))
                if ok != attempt["git_check"]:
                    raise ValueError("Application mismatch")
                reference = dataset[row["case"]]["patch"]
                overlap = None
                if changed_lines(reference):
                    overlap = recheck.overlaps(
                        name, (drafts / (key + ".patch")).read_bytes(), key, reference
                    )
                checked.append(
                    {
                        "case": row["case"],
                        "model": model,
                        "patch": key,
                        "path": name,
                        "applies": ok,
                        "reference_file": name in corpus.paths(reference),
                        "replaced_line": overlap,
                    }
                )
    return checked


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
