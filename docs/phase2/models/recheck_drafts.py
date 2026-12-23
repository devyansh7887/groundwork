"""Post-run check of the recorded single-file diffs, separate from inference."""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "backend"))

from bench import corpus, phase2, recheck
from bench.audit import changed_lines


def main() -> None:
    tasks = phase2.load_tasks(offline=True)[:5]
    dataset = corpus.dataset(offline=True)
    drafts = corpus.CACHE / "drafts"
    for model in ("1.5b", "7b"):
        lines = (HERE / f"solver-{model}-hybrid.jsonl").read_text().splitlines()
        for task, line in zip(tasks, lines, strict=True):
            row = json.loads(line)
            if row["case"] != task["case"] or row["sha"] != task["sha"]:
                raise ValueError("Unexpected task")
            for attempt in row["attempts"]:
                key = attempt["patch"]
                if not key:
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
                print(
                    model,
                    row["case"],
                    name,
                    ok,
                    name in corpus.paths(reference),
                    overlap,
                )


if __name__ == "__main__":
    main()
