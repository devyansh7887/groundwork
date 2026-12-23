"""Report one frozen split. No solver-emitted 'solved' flags are accepted."""

from __future__ import annotations

import argparse
import json
import math
import random
import re
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

from bench.adjudicate import HASH, adjudicate, require
from bench.corpus import DOCS, digest, manifest, paths

SEED = 20261222
DRAWS = 10_000
KNOWN = {"solved", "wrong", "timeout", "no_patch"}


def number(value: object) -> bool:
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def row_key(row: dict) -> tuple:
    return row["case"], row["repeat"], row["arm"]


def validate(row: dict, task: dict, config: dict, record: dict) -> None:
    require({"sha", "config", "status"} <= row.keys(), "missing row fields")
    require(
        row["sha"] == task["sha"] and row["config"] == digest(config),
        "configuration drift",
    )
    require(
        row["status"] in ("infra_error", "timeout", "pending", "no_patch", "retrieved"),
        "unsupported outcome",
    )
    require(
        not {
            "solved",
            "applies",
            "fixed",
            "reproduced",
            "suite_clean",
            "first_solved",
            "runner_s",
            "scores",
        }
        & row.keys(),
        "untrusted adjudication",
    )
    for field in ("usd", "seconds"):
        require(row.get(field) is None or number(row[field]), field)
    require(
        row.get("tokens") is None
        or (type(row["tokens"]) is int and row["tokens"] >= 0),
        "tokens",
    )
    if "error" in row:
        require(
            isinstance(row["error"], str)
            and bool(re.fullmatch(r"[a-zA-Z0-9_]{1,80}", row["error"])),
            "invalid diagnostic",
        )
    for flag in ("sampled_target", "tests_apply", "gold_applies", "together_apply"):
        if flag in row:
            require(type(row[flag]) is bool, "invalid flag")
    failed = row["status"] in ("timeout", "infra_error")
    if "sample" in row:
        require(
            isinstance(row["sample"], str)
            and HASH.fullmatch(row["sample"]) is not None,
            "bad sample",
        )
    if failed and "top3" not in row:
        require(
            not {"hit", "sampled_target", "attempts"} & row.keys(),
            "result without ranking",
        )
        return
    require(number(row.get("seconds")) and "sample" in row, "invalid run")
    top = row.get("top3")
    require(
        isinstance(top, list)
        and all(isinstance(p, str) for p in top)
        and len(set(top)) == len(top) <= 3,
        "ranked paths",
    )
    targets = {name for name in paths(record["patch"]) if name.endswith(".py")}
    require(row.get("hit") is bool(targets.intersection(top)), "incorrect gold join")
    if row["hit"]:
        require(row.get("sampled_target", True), "hit outside sample")
    if config["model"] is None:
        require(
            (failed or row["status"] == "retrieved") and "attempts" not in row,
            "unexpected draft",
        )
        return
    if row.get("error") == "no_eligible_window":
        require(
            row["status"] == "no_patch" and row.get("attempts") == [],
            "unexpected attempt",
        )
        return
    if failed and not row.get("attempts"):
        return
    attempts = row.get("attempts")
    require(
        isinstance(attempts, list)
        and 1 <= len(attempts) <= (1 if row["arm"] == "baseline" else 2),
        "attempt budget",
    )
    for item in attempts:
        require(isinstance(item, dict) and "patch" in item, "bad attempt")
        for key in ("patch", "edit_digest"):
            value = item.get(key)
            require(
                value is None
                or (isinstance(value, str) and HASH.fullmatch(value) is not None),
                "patch digest",
            )
        require(
            item.get("tokens") is None
            or type(item["tokens"]) is int
            and item["tokens"] >= 0,
            "bad usage",
        )
        require(
            item.get("git_check") is None or type(item["git_check"]) is bool,
            "bad application flag",
        )
        require(
            not item.get("git_check") or item["patch"] is not None,
            "application without patch",
        )
    if not failed:
        expected = "pending" if any(item["patch"] for item in attempts) else "no_patch"
        require(row["status"] == expected, "draft status mismatch")


def join(
    spec: dict,
    split: str,
    rows: list[dict],
    config: dict,
    data: dict,
    policy: dict | None = None,
    evidence: Path | None = None,
) -> list[dict]:
    require(
        config.get("manifest") == digest(spec) and "model" in config, "wrong manifest"
    )
    require((policy is None) == (evidence is None), "incomplete trust configuration")
    repeats = spec["repeats"]
    require(
        bool(repeats)
        and all(type(x) is int and x >= 0 for x in repeats)
        and len(repeats) == len(set(repeats)),
        "invalid repeats",
    )
    tasks = {t["case"]: t for t in spec["tasks"] if t["split"] == split}
    require(
        bool(tasks) and len(tasks) == sum(t["split"] == split for t in spec["tasks"]),
        "bad tasks",
    )
    assigned = {
        (case, repeat, arm)
        for case in tasks
        for repeat in spec["repeats"]
        for arm in spec["arms"]
    }
    seen, samples = {}, {}
    for source in rows:
        require(
            isinstance(source, dict)
            and isinstance(source.get("case"), str)
            and isinstance(source.get("arm"), str)
            and "repeat" in source,
            "invalid key",
        )
        row = source.copy()
        key = row_key(row)
        case, repeat, _ = key
        require(
            type(repeat) is int and key in assigned and key not in seen,
            "unknown or duplicate attempt",
        )
        task, record = tasks[case], data[case]
        validate(row, task, config, record)
        # Acquisition can fail before ranking. A later model outage does not invalidate a completed ranking.
        if "sample" in row:
            require(
                samples.setdefault(case, row["sample"]) == row["sample"],
                "unmatched source",
            )
        if row["status"] == "no_patch":
            row.update(first_solved=False, applies=False)
        if row.get("attempts") and row["status"] not in ("infra_error", "timeout"):
            scores = []
            for i, candidate in enumerate(row["attempts"]):
                if not candidate["patch"]:
                    scores.append({"status": "no_patch", "applies": False})
                elif policy is not None and evidence is not None:
                    scores.append(adjudicate(row, task, record, i, policy, evidence))
                else:
                    scores.append({"status": "pending"})
            row["first_solved"] = metric(scores[0], "solved")
            # If repair produced no diff, preserve the last generated candidate and its evidence state.
            generated = [
                score
                for attempt, score in zip(row["attempts"], scores)
                if attempt["patch"]
            ]
            row.update(generated[-1] if generated else scores[-1])
        seen[key] = row
    return [
        seen.get((c, r, a), {"case": c, "repeat": r, "arm": a, "status": "missing"})
        for c, r, a in sorted(assigned)
    ]


def metric(row: dict, key: str) -> bool | None:
    if key == "solved":
        return row["status"] == "solved" if row["status"] in KNOWN else None
    return row.get(key)


def compare(rows: list[dict], left: str, right: str, key: str) -> dict:
    """Each task contributes its mean paired difference across matched repeats."""
    values = {row_key(row): metric(row, key) for row in rows}
    by_case = defaultdict(list)
    wins = losses = assigned = 0
    for (case, repeat, arm), value in values.items():
        if arm != left:
            continue
        assigned += 1
        other = values.get((case, repeat, right))
        if value is None or other is None:
            continue
        delta = int(value) - int(other)
        wins += delta > 0
        losses += delta < 0
        by_case[case].append(delta)
    diffs = [mean(by_case[c]) for c in sorted(by_case)]
    pairs = sum(map(len, by_case.values()))
    result = {
        "wins": wins,
        "losses": losses,
        "ties": pairs - wins - losses,
        "paired": pairs,
        "excluded": assigned - pairs,
        "issues": len(diffs),
        "delta": None,
        "ci95": None,
    }
    if diffs:
        rng = random.Random(SEED)
        n = len(diffs)
        boot = sorted(sum(rng.choices(diffs, k=n)) / n for _ in range(DRAWS))
        result.update(
            delta=round(mean(diffs), 6), ci95=[round(boot[i], 6) for i in (249, 9749)]
        )
    return result


def timing(rows: list[dict], key: str) -> dict:
    xs = sorted(r[key] for r in rows if r.get(key) is not None)
    return {
        p: xs[math.ceil(p * len(xs) / 100) - 1] if xs else None for p in (50, 95)
    } | {"n": len(xs)}


def arm_report(rows: list[dict]) -> dict:
    n = len(rows)
    out = {
        "assigned": n,
        "counts": dict(Counter(r["status"] for r in rows)),
        "errors": dict(Counter(r["error"] for r in rows if "error" in r)),
        "seconds": timing(rows, "seconds"),
        "runner_seconds": timing(rows, "runner_s"),
    }
    for key in (
        "sampled_target",
        "hit",
        "applies",
        "reproduced",
        "fixed",
        "suite_clean",
        "first_solved",
        "solved",
    ):
        values = [metric(row, key) for row in rows]
        out[key] = {
            "yes": values.count(True),
            "no": values.count(False),
            "unknown": values.count(None),
        }
    solved = out["solved"]["yes"]
    for field in ("usd", "tokens"):
        xs = [r[field] for r in rows if r.get(field) is not None]
        out[field] = {"n": len(xs), "total": sum(xs) if xs else None}
    out["usd_per_solve"] = (
        out["usd"]["total"] / solved
        if solved and out["usd"]["n"] == n and not out["solved"]["unknown"]
        else None
    )
    return out


def summary(rows: list[dict]) -> dict:
    arms = sorted({r["arm"] for r in rows})
    return {
        "arms": {a: arm_report([r for r in rows if r["arm"] == a]) for a in arms},
        "bootstrap": {"unit": "issue", "draws": DRAWS, "seed": SEED},
        "paired": {
            f"groundwork_minus_{other}": {
                k: compare(rows, "groundwork", other, k)
                for k in ("hit", "first_solved", "solved")
            }
            for other in ("baseline", "no_graph")
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=["pilot", "locked"])
    parser.add_argument("attempts", type=Path)
    parser.add_argument("--policy", type=Path)
    parser.add_argument("--evidence", type=Path)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    if bool(args.policy) != bool(args.evidence):
        parser.error("policy and evidence must be supplied together")
    _, data = manifest(offline=args.offline)
    spec = json.loads((DOCS / "manifest.json").read_text())
    config = json.loads(args.attempts.with_suffix(".config.json").read_text())
    rows = [json.loads(line) for line in args.attempts.read_text().splitlines()]
    policy = json.loads(args.policy.read_text()) if args.policy else None
    joined = join(spec, args.split, rows, config, data, policy, args.evidence)
    print(json.dumps(summary(joined), indent=2))
    if any(r["status"] in ("missing", "infra_error", "pending") for r in joined):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
