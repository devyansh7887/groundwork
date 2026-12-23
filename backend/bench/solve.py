"""Freeze and replay local, paired structured drafting without evaluator access."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import platform
import sys
from pathlib import Path
from time import perf_counter

import httpx

import evidence
import provider
import retrieval
import solver
from bench import corpus, phase2
from bench.corpus import CACHE, ROOT, digest
from telemetry import stage

MODELS = {
    "1.5b": (
        "comparison/local.gguf",
        "cc324af070c2ecbfd324a30884d2f951a7ff756aba85cb811a6ec436933bb046",
    ),
    "7b": (
        "phase2/qwen2.5-coder-7b-instruct-q4_k_m.gguf",
        "509287f78cb4d4cf6b3843734733b914b2c158e43e22a7f4bf5e963800894d3c",
    ),
}
ARMS = ("keyword", "lexical", "graph", "hybrid")
BUILD = "b13638-cbe12fcef"


def tasks(split: str) -> list[dict]:
    if split == "heldout":
        return phase2.load_tasks()
    return [t for t in corpus.manifest(offline=True)[0] if t["split"] == split]


def configuration(split: str, cases: list[dict]) -> dict:
    implementation = [
        "bench/solve",
        "bench/phase2",
        "bench/corpus",
        "cartographer",
        "contribution_drafter",
        "edit_checks",
        "evidence",
        "ingestor",
        "prompt_guard",
        "provider",
        "retrieval",
        "solver",
        "structured_edits",
    ]
    return {
        "split": split,
        "cases": [t["case"] for t in cases],
        "task_digest": digest(cases),
        "runtime": BUILD,
        "platform": platform.machine(),
        "python": sys.version.split()[0],
        "prompt": solver.VERSION,
        "instructions_digest": digest(solver.PROMPT.encode()),
        "settings": provider.SETTINGS.model_dump(),
        "max_calls": solver.CALLS,
        "deadline_s": solver.DEADLINE,
        "max_tools": solver.TOOLS,
        "models": {
            key: {"sha256": sha, "arms": list(ARMS) if key == "1.5b" else ["hybrid"]}
            for key, (_, sha) in MODELS.items()
        },
        "implementation": {
            name + ".py": digest((ROOT / "backend" / (name + ".py")).read_bytes())
            for name in implementation
        },
    }


def server(model: str) -> None:
    if (
        provider.MODE != "local"
        or provider.SOLVER != "structured"
        or not provider.enabled()
    ):
        raise ValueError("Requires explicit structured local inference.")
    if provider.MODEL != f"qwen2.5-coder-{model}-q4_k_m":
        raise ValueError("Model alias mismatch")
    path, sha = MODELS[model]
    expected = (ROOT / ".local/llm" / path).resolve()
    with httpx.Client(trust_env=False, timeout=3) as client:
        info = client.get("http://127.0.0.1:8089/props").raise_for_status().json()
    if (
        (ROOT / info["model_path"]).resolve() != expected
        or info["model_alias"] != provider.MODEL
        or info["build_info"] != BUILD
        or info["total_slots"] != 1
        or info["default_generation_settings"]["n_ctx"] != provider.SETTINGS.context
    ):
        raise ValueError("Unpinned inference configuration")
    with expected.open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != sha:
            raise ValueError("Model weight integrity error")


def retain(data: bytes, folder: str, ext: str) -> str:
    key = digest(data)
    root = CACHE / folder
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = root / (key + ext)
    if not path.exists():
        with path.open("xb") as fp:
            fp.write(data)
    if digest(path.read_bytes()) != key:
        raise ValueError("Local artifact integrity error")
    return key


def export(attempt: dict) -> dict:
    """Local-only raw proposals. Never publish prompts, free text, quotes or diffs."""
    patch = attempt.get("diff")
    edit = attempt.get("edit")
    reason = attempt["reason"]
    details = None
    if reason == "static_rejection":
        details = (attempt.get("error") or "other").split()[0]
        if details not in {
            "Both",
            "Invalid",
            "Missing",
            "Unseen",
            "Redacted",
            "Unchanged",
            "No",
            "Duplicate",
            "Unsafe",
            "Only",
            "Lost",
            "Avoid",
            "Keep",
            "New",
            "Unknown",
            "Preserve",
            "Source",
            "Stale",
            "Empty",
            "Binary",
        }:
            details = "other"
    return {
        "patch": retain(patch.encode(), "drafts", ".patch") if patch else None,
        "edit_digest": retain(
            json.dumps(
                edit, sort_keys=True, ensure_ascii=False, separators=(",", ":")
            ).encode(),
            "proposals",
            ".json",
        )
        if edit
        else None,
        "git_check": attempt["applies"],
        "reason": reason,
        "detail": details,
        "action": edit["action"] if edit else None,
        "ranges": [
            {k: c[k] for k in ("path", "start", "end", "sha")}
            | {"digest": digest(c["quote"].encode())}
            for c in attempt.get("citations", [])
        ],
        **{
            k: attempt.get(k)
            for k in (
                "tokens",
                "prompt_tokens",
                "completion_tokens",
                "seconds",
                "model_s",
            )
        },
    }


async def run_one(task: dict, arm: str, model: str, config: str) -> dict:
    start = perf_counter()
    row = {
        "case": task["case"],
        "sha": task["sha"],
        "repeat": 0,
        "arm": arm,
        "config": config,
        "model": model,
        "weights": MODELS[model][1],
        "prompt": solver.VERSION,
        "attempts": [],
        "usd": 0,
        "tokens": None,
        "status": "infra_error",
    }
    with stage("solve", task=task["case"], target=task["sha"]) as trace:
        try:
            with stage("sample"):
                statement, files = phase2.solver_input(task, improved=True)
                row.update(
                    sample=digest(files),
                    statement=digest(statement.encode()),
                    selected=len(files),
                )
            with stage("mapping", "sample"):
                index = retrieval.build_index(files)
            with stage("retrieval", "mapping"):
                ranked = retrieval.rank(index, files, statement, arm=arm, limit=8)
                row["top3"] = [w["path"] for w in ranked[:3]]
            with stage("verification", "retrieval"):
                windows = evidence.check_all(
                    files,
                    index,
                    task["sha"],
                    [
                        dict(
                            w,
                            sha=task["sha"],
                            kind="definition" if w.get("symbol") else "excerpt",
                            claim="",
                        )
                        for w in ranked
                    ],
                )
            row["source_s"] = round(perf_counter() - start, 5)
            title, _, body = statement.partition("\n")
            try:
                result = await solver.solve(
                    files, windows, {"title": title, "body": body}, task["sha"]
                )
            except ValueError as exc:
                if str(exc) != "No eligible observed Python source.":
                    raise
                row.update(status="no_patch", tokens=0, error="no_source")
            else:
                attempts = [export(a) for a in result["attempts"]]
                status = "pending" if result["diff"] else "no_patch"
                if attempts[-1]["reason"] == "infrastructure_error":
                    status = "infra_error"
                row.update(
                    attempts=attempts,
                    trajectory=result["trajectory"],
                    tokens=result["tokens"],
                    status=status,
                )
        except provider.ProviderError as exc:
            row.update(error=f"provider_{exc.code}")
        except (
            OSError,
            ValueError,
            RuntimeError,
            TimeoutError,
            httpx.HTTPError,
        ) as exc:
            row.update(error=type(exc).__name__)
        row["seconds"] = round(perf_counter() - start, 5)
        trace.set_attribute("outcome", row["status"])
        return row


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "run"))
    parser.add_argument("split", choices=("pilot", "locked", "heldout"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--model", choices=MODELS, default="1.5b")
    parser.add_argument("--arm", choices=ARMS, default="hybrid")
    parser.add_argument(
        "--limit", type=int, help="Freeze or run the first N cases in manifest order."
    )
    args = parser.parse_args()
    if os.environ.get("PYTHONHASHSEED") != "0":
        parser.error("Set PYTHONHASHSEED=0")
    cases = tasks(args.split)
    if args.limit is not None:
        if not 1 <= args.limit <= len(cases):
            parser.error("--limit must be between 1 and the number of cases.")
        cases = cases[: args.limit]
    spec = configuration(args.split, cases)
    config = args.directory / "solver.config.json"
    if args.mode == "freeze":
        args.directory.mkdir(parents=True, exist_ok=True)
        with config.open("x") as fp:
            json.dump(spec, fp, indent=2)
            fp.write("\n")
        print("Frozen", digest(spec))
        return
    if json.loads(config.read_text()) != spec:
        parser.error(
            "Configuration changed. Preserve prior data and start another run."
        )
    if args.arm not in spec["models"][args.model]["arms"]:
        parser.error("Unassigned model and arm.")
    server(args.model)
    out = args.directory / f"solver-{args.model}-{args.arm}.jsonl"
    previous = (
        [json.loads(line) for line in out.read_text().splitlines()]
        if out.exists()
        else []
    )
    if any(
        r["config"] != digest(spec) or r["arm"] != args.arm or r["model"] != args.model
        for r in previous
    ) or ([r["case"] for r in previous] != spec["cases"][: len(previous)]):
        parser.error("Cannot resume inconsistent run.")
    with out.open("a") as target:
        for task in cases[len(previous) :]:
            row = await run_one(task, args.arm, args.model, digest(spec))
            print(json.dumps(row, sort_keys=True), file=target, flush=True)
            print(
                row["case"], row["status"], row.get("error"), row["seconds"], flush=True
            )
            previous.append(row)
    if any(r["status"] == "infra_error" for r in previous):
        raise SystemExit(2)


if __name__ == "__main__":
    asyncio.run(main())
