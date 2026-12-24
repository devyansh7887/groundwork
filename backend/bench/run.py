"""Replay retrieval, optionally request structured drafts. Never execute target code."""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
from subprocess import SubprocessError
from time import perf_counter
from zipfile import BadZipFile

from bench.corpus import CACHE, DOCS, ROOT, applies, digest, manifest, paths, snapshot
from evidence import check_all
from ingestor import select
from retrieval import build_index, rank
from telemetry import stage


def configuration(spec: dict, model: str | None) -> dict:
    files = [
        "ingestor.py",
        "cartographer.py",
        "retrieval.py",
        "evidence.py",
        "bench/run.py",
        "bench/corpus.py",
    ]
    if model:
        files.extend(
            [
                "contribution_drafter.py",
                "provider.py",
                "prompt_guard.py",
                "edit_checks.py",
            ]
        )
    return {
        "manifest": digest(spec),
        "model": model,
        "implementation": {
            name: digest((ROOT / "backend" / name).read_bytes()) for name in files
        },
    }


def select_sources(sources: dict[str, bytes], query: str) -> dict[str, str]:
    files = {}
    for name in select({k: len(v) for k, v in sources.items()}, query):
        raw = sources[name]
        if b"\0" not in raw:
            try:
                files[name] = raw.decode("utf8")
            except UnicodeDecodeError:
                continue
    return files


async def generate(
    row: dict,
    issue: str,
    files: dict[str, str],
    windows: list[dict],
    drafts: Path,
    seconds: float,
) -> None:
    from contribution_drafter import draft
    from provider import ProviderError

    title, _, body = issue.partition("\n")
    try:
        async with asyncio.timeout(seconds):
            result = await draft(
                files,
                windows,
                {"title": title, "body": body},
                row["sha"],
                repair=row["arm"] != "baseline",
            )
    except ValueError:
        row.update(
            status="no_patch", error="no_eligible_window", tokens=0, usd=0, attempts=[]
        )
        return
    except ProviderError as exc:
        row.update(status="infra_error", error=f"provider_{exc.code}")
        return
    row.update(
        tokens=result["tokens"], usd=result.get("usd"), status="no_patch", attempts=[]
    )
    for attempt in result["attempts"]:
        error = attempt.get("error") or ""
        patch = attempt.get("diff") or ""
        key = None
        if patch:
            key = digest(patch.encode())
            drafts.mkdir(mode=0o700, exist_ok=True, parents=True)
            target = drafts / (key + ".patch")
            if not target.exists():
                with target.open("xb") as out:
                    out.write(patch.encode())
            if digest(target.read_bytes()) != key:
                raise ValueError("patch integrity error")
            row["status"] = "pending"
        row["attempts"].append(
            {
                "patch": key,
                "edit_digest": digest(attempt["edit"]) if attempt.get("edit") else None,
                "reason": {
                    "Choose a": "path",
                    "Use one": "anchor",
                    "No complete": "incomplete_or_abstained",
                    "A bounded": "size_or_binary",
                    "Both versions": "syntax",
                    "No executable": "no_change",
                    "Git rejected": "apply",
                    "New call": "call_cycle",
                    "Keep imports": "imports",
                    "Lost return,": "lost_statement",
                    "Lost standalone": "lost_call",
                    "Avoid dynamic": "dynamic_execution",
                    "Unknown identifier.": "identifier",
                }.get(" ".join(error.split()[:2]), "other" if error else None),
                "tokens": attempt.get("tokens"),
                "git_check": attempt.get("applies"),
                "error": "invalid" if error else None,
            }
        )

    if any("provider_error" in item for item in result["attempts"]):
        row.update(status="infra_error", error="repair_unavailable")


def reference_checks(source: dict[str, bytes], record: dict) -> dict:
    """Evaluator data never reaches the ranker or model."""
    return {
        "gold_applies": applies(source, record["patch"]),
        "tests_apply": applies(source, record["test_patch"]),
        "together_apply": applies(source, record["patch"] + record["test_patch"]),
    }


async def attempt(
    row: dict, sources: dict[str, bytes], query: str, spec: dict, drafts: Path | None
) -> None:
    start = perf_counter()
    try:
        with stage("sample"):
            files = select_sources(sources, query)
            row.update(sample=digest(files), selected=len(files))
        with stage("mapping", "sample"):
            index = build_index(files)
        mapped = perf_counter()
        with stage("retrieval", "mapping"):
            windows = rank(
                index,
                files,
                query,
                arm=spec["arms"][row["arm"]],
                limit=spec["ranking_limit"],
            )
        ranked = perf_counter()
        row.update(
            indexed=len(index["files"]),
            top3=[w["path"] for w in windows[:3]],
            map_s=round(mapped - start, 6),
            rank_s=round(ranked - mapped, 6),
        )
        remaining = spec["budget_seconds"] - (ranked - start)
        if remaining <= 0:
            raise TimeoutError
        if drafts is not None:
            with stage("verification", "retrieval"):
                windows = check_all(
                    files,
                    index,
                    row["sha"],
                    [
                        dict(
                            w,
                            sha=row["sha"],
                            kind="definition" if w.get("symbol") else "excerpt",
                        )
                        for w in windows
                    ],
                )
            await generate(row, query, files, windows, drafts, remaining)
        else:
            row.update(status="retrieved", tokens=0, usd=0)
    except TimeoutError:
        row.update(status="timeout")
    except (OSError, ValueError, SubprocessError, RuntimeError) as error:
        row.update(status="infra_error", error=type(error).__name__)
    finally:
        row["seconds"] = round(perf_counter() - start, 6)


async def run(split: str, output: Path, *, offline: bool, model: str | None) -> None:
    tasks, data = manifest(offline=offline)
    spec = json.loads((DOCS / "manifest.json").read_text())
    config = configuration(spec, model)
    drafts = CACHE / "drafts" if model else None
    with output.open("x") as log:
        with output.with_suffix(".config.json").open("x") as handle:
            handle.write(json.dumps(config, indent=2) + "\n")
        for task in tasks:
            if task["split"] != split:
                continue
            case = task["case"]
            record = data[case]
            query = record["problem_statement"]
            fresh = perf_counter()
            try:
                sources = snapshot(task, offline=offline)
                load_s = round(perf_counter() - fresh, 6)
                checks = reference_checks(sources, record)
                targets = {
                    name for name in paths(record["patch"]) if name.endswith(".py")
                }
                if not targets:
                    raise ValueError("no Python targets")
            except (OSError, ValueError, SubprocessError, BadZipFile) as exc:
                error = type(exc).__name__
            else:
                error = None
            for repeat in spec["repeats"]:
                for arm in spec["arms"]:
                    row = {
                        "case": case,
                        "sha": task["sha"],
                        "arm": arm,
                        "repeat": repeat,
                        "config": digest(config),
                        "status": "infra_error",
                        "tokens": None,
                        "usd": None,
                    }
                    if error:
                        row["error"] = error
                    else:
                        with stage("benchmark", target=task["sha"], task=case) as span:
                            span.set_attribute("arm", arm)
                            await attempt(row, sources, query, spec, drafts)
                            span.set_attribute("outcome", row["status"])
                        row.update(checks, load_s=load_s)
                        if "top3" in row:
                            row.update(
                                hit=bool(set(row["top3"]) & targets),
                                sampled_target=bool(
                                    set(select_sources(sources, query)) & targets
                                ),
                            )
                    print(
                        json.dumps(row, sort_keys=True, allow_nan=False),
                        file=log,
                        flush=True,
                    )
                    print(case, arm, row["status"], row.get("error", ""), flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=["pilot", "locked"])
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--offline", action="store_true", help="require cached input data, no provider"
    )
    parser.add_argument(
        "--generate",
        action="store_true",
        help="send public code to configured provider",
    )
    args = parser.parse_args()
    model = None
    if args.generate:
        if args.offline:
            parser.error("--offline cannot call providers")
        from provider import MODE, MODEL, enabled

        if MODE != "local" or not enabled():
            parser.error(
                "configure GROUNDWORK_PROVIDER=local and a fixed GROUNDWORK_MODEL"
            )
        model = MODEL
    asyncio.run(run(args.split, args.output, offline=args.offline, model=model))


if __name__ == "__main__":
    main()
