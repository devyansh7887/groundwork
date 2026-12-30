"""Join published SWE-bench agent results by ID. No inference or target code execution."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import runpy
from collections import Counter
from pathlib import Path
from statistics import median
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
HIST = ROOT.parent / "phase2"
REV = "40f164d5b8f1d249bf95a6df8b74b577fd8e519d"
PREFIX = (
    f"https://raw.githubusercontent.com/SWE-bench/experiments/{REV}/evaluation/verified"
)
SOURCES = {
    "mini_qwen25_32b": (
        "20250803_mini-v1.0.0_qwen2-5-coder-32b-instruct/per_instance_details.json",
        "1e1b660b44d4c278c83dd35ac6c54e8d267cbfbe94dd7c4b41877125e5ab9f29",
    ),
    "openhands_qwen3_30b": (
        "20250805_openhands-Qwen3-Coder-30B-A3B-Instruct/results/results.json",
        "1730846aa8e8f1d91ed6274aee798a02d89ba12a9ef1a66555a3cf12a1a0eac2",
    ),
    "swe_agent_sonnet4": (
        "20250522_sweagent_claude-4-sonnet-20250514/results/results.json",
        "7aff3cfcbfe5eac6239982f5eb55e3e34387ed0e93b5a41b880b235e39cc4355",
    ),
}


def load(path: Path):
    return json.loads(path.read_bytes())


def require(value: bool, message: str):
    if not value:
        raise ValueError(message)


def extract(ids: set[str], directory: Path | None = None) -> dict:
    results = {}
    for agent, (suffix, expected) in SOURCES.items():
        if directory:
            data = (directory / suffix.split("/")[0]).read_bytes()
        else:
            with urlopen(f"{PREFIX}/{suffix}", timeout=45) as response:
                data = response.read()
        require(hashlib.sha256(data).hexdigest() == expected, f"{agent} hash mismatch")
        raw = json.loads(data)
        if suffix.endswith("per_instance_details.json"):
            require(len(raw) == 500 and ids <= raw.keys(), "Verified IDs missing")
            require(
                all(type(raw[i]["resolved"]) is bool for i in ids), "Missing labels"
            )
            solved = {i for i in ids if raw[i]["resolved"]}
            missing = set()
        else:
            # The two aggregate submissions have positive lists, no individual
            # negative labels. Keep the explicit missing-log distinction.
            solved = ids.intersection(raw["resolved"])
            missing = ids.intersection(raw["no_logs"] + raw["no_generation"])
        require(not (solved & missing), f"{agent} contradicts its missing list")
        results[agent] = {
            "published_resolved": sorted(solved),
            "missing_log_or_generation": sorted(missing),
        }
    return results


def historical() -> dict:
    # Recompute the checked-in timing and memory report, validating original
    # task pairings and model configurations before adding the VM outcomes.
    summary = runpy.run_path(str(HIST / "continuation/report.py"))["report"]()
    require(
        summary == load(HIST / "continuation/results.json"), "Generation totals differ"
    )
    outcomes = load(HIST / "continuation/outcomes.json")["models"]
    result = {}
    for model, metrics in summary.items():
        calls, decisions = [], {}
        for runfile, folder in [
            ("runtime-reviewed.json", "models"),
            ("runtime-continuation.json", "continuation/data"),
        ]:
            runtime = load(HIST / runfile)["cases"]
            for line in (
                (HIST / folder / f"solver-{model}-hybrid.jsonl")
                .read_text()
                .splitlines()
            ):
                row = json.loads(line)
                case = row["case"]
                calls.extend(attempt["model_s"] for attempt in row["attempts"])
                if row["status"] == "pending":
                    patch = row["attempts"][-1]["patch"]
                    decisions[case] = runtime[case]["candidates"][patch]["outcome"]
                else:
                    decisions[case] = "no_patch"
        counts = Counter(decisions.values())
        require(len(calls) == metrics["calls"], "Model calls differ")
        require(
            len(decisions) == outcomes[model]["assigned"] == metrics["cases"],
            "Incomplete pairing",
        )
        require(
            all(outcomes[model][key] == n for key, n in counts.items()),
            "VM counts differ",
        )
        result[model] = {
            "calls": len(calls),
            "model_call_median_s": round(median(calls), 6),
            "model_call_p95_s": sorted(calls)[math.ceil(0.95 * len(calls)) - 1],
            "issue_median_s": metrics["median_s"],
            "issue_p95_s": metrics["p95_s"],
            "server_rss_sample_max_mib": metrics["server_rss_sample_max_mib"],
            "system_free_sample_min_pct": metrics["system_free_sample_min_pct"],
            "tokens": metrics["tokens"],
            "api_usd": metrics["usd"],
            "summary": outcomes[model],
            "historical_decisions": decisions,
        }
    return result


def report(agents: dict, cohorts: dict[str, list[str]]) -> dict:
    require(agents.keys() == SOURCES.keys(), "Unexpected baseline list")
    ids = set().union(*cohorts.values())
    require(len(ids) == sum(map(len, cohorts.values())), "Duplicate case IDs")
    require(
        len(cohorts["phase2"]) == 30 and len(cohorts["phase4"]) == 108,
        "Unexpected cohort size",
    )
    results = {"revision": REV, "historical_local": historical(), "external": {}}
    for model in results["historical_local"].values():
        require(
            model["historical_decisions"].keys() == set(cohorts["phase2"]),
            "Historical IDs differ",
        )
    historical_verified = {
        case
        for case, outcome in results["historical_local"]["7b"][
            "historical_decisions"
        ].items()
        if outcome == "verified"
    }
    for cohort, group in cohorts.items():
        external = {}
        for agent, evidence in agents.items():
            solved, missing = (
                evidence[k] for k in ("published_resolved", "missing_log_or_generation")
            )
            require(
                set(solved + missing) <= ids
                and len(set(solved + missing)) == len(solved + missing),
                "Invalid agent labels",
            )
            external[agent] = {
                "denominator": len(group),
                "resolved": len(set(group) & set(solved)),
                "missing_log_or_generation": sorted(set(group) & set(missing)),
            }
            if cohort == "phase2":
                external[agent]["also_historically_verified_7b"] = sorted(
                    historical_verified.intersection(solved)
                )
        results["external"][cohort] = external
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--verify-online",
        action="store_true",
        help="Rebuild the compact labels from three pinned public files",
    )
    args = parser.parse_args()
    require(
        hashlib.sha256((ROOT / "manifest.json").read_bytes()).hexdigest()
        == "1e871b7574ef9e4f05c31748890d2907792cdd45f6a93d9166925b2843d12bcf",
        "Frozen manifest changed",
    )
    cohorts = {
        "phase2": [r["case"] for r in load(HIST / "heldout.json")["tasks"]],
        "phase4": [r["case"] for r in load(ROOT / "manifest.json")],
    }
    ids = set().union(*cohorts.values())
    labels = load(ROOT / "agents-labels.json")
    if args.verify_online:
        require(extract(ids) == labels, "Source labels differ")
    print(json.dumps(report(labels, cohorts), indent=2))


if __name__ == "__main__":
    main()
