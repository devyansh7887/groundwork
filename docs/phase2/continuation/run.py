"""Only change the case selector. Preserve the frozen solver, weights and budgets."""

import asyncio
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "backend"))
from bench import solve


def remaining(split: str) -> list[dict]:
    if split != "heldout":
        raise ValueError("Expected heldout")
    original = HERE.parent / "models"
    tasks = solve.phase2.load_tasks()
    prior = json.loads((original / "solver.config.json").read_text())
    if prior != solve.configuration(split, tasks[:5]):
        raise ValueError("Prior configuration differs")
    for model in solve.MODELS:
        path = original / f"solver-{model}-hybrid.jsonl"
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        if [r["case"] for r in rows] != prior["cases"] or any(
            r["config"] != solve.digest(prior)
            or r["model"] != model
            or r["arm"] != "hybrid"
            for r in rows
        ):
            raise ValueError("Prior paired observations are inconsistent")
    if len(tasks) != 30 or len({row["case"] for row in tasks}) != 30:
        raise ValueError("Expected 30 unique tasks")
    return tasks[5:]


if __name__ == "__main__":
    solve.tasks = remaining
    asyncio.run(solve.main())
