"""Freeze and replay Phase 2 issue inputs. Only trusted evaluation code handles labels."""

from __future__ import annotations

import argparse
import html
import json
import re

from bench import corpus
from ingestor import select

DOCS = corpus.ROOT / "docs" / "phase2"
SELECTION = DOCS / "heldout-selection.json"
MANIFEST = DOCS / "heldout.json"


def _statement(raw: str, omitted: list[list[int | None]]) -> str:
    return "".join(
        line
        for n, line in enumerate(raw.splitlines(keepends=True), 1)
        if not any(lo <= n and (hi is None or n <= hi) for lo, hi in omitted)
    )


def _tasks(selection: dict, data: dict[str, dict]) -> list[dict]:
    previous = corpus.tasks(data)
    seen_cases = {t["case"] for t in previous}
    seen_issues = {t["issue"] for t in previous}
    result = []
    projects = selection["projects"]
    for n in range(max(map(len, projects.values()))):
        for repo, group in projects.items():
            if n >= len(group):
                continue
            pr, issue, category = group[n]
            case = f"{repo.replace('/', '__')}-{pr}"
            issue_url = f"https://github.com/{repo}/issues/{issue}"
            row = data[case]
            if (
                case in seen_cases
                or issue_url in seen_issues
                or case in selection["exclude"]
            ):
                raise ValueError("Overlapping or excluded case")
            seen_cases.add(case)
            seen_issues.add(issue_url)
            counts = {
                k: len(json.loads(row[k])) for k in ("FAIL_TO_PASS", "PASS_TO_PASS")
            }
            if repo != row["repo"] or not min(counts.values()) or not row["test_patch"]:
                raise ValueError("Missing test group or invalid repo")
            omitted = selection["omit_lines_inclusive"].get(case, [])
            prompt = _statement(row["problem_statement"], omitted)
            result.append(
                {
                    "case": case,
                    "repo": repo,
                    "split": "heldout",
                    "issue": issue_url,
                    "pull": f"https://github.com/{repo}/pull/{pr}",
                    "category": category,
                    "difficulty": row["difficulty"],
                    "sha": row["base_commit"],
                    "env_setup": row["environment_setup_commit"],
                    "version": row["version"],
                    "fail_to_pass": counts["FAIL_TO_PASS"],
                    "pass_to_pass": counts["PASS_TO_PASS"],
                    "omit_lines": omitted,
                    "solver_sha256": corpus.digest(prompt.encode()),
                    "hashes": {
                        k: corpus.digest(row[k].encode())
                        for k in (
                            "problem_statement",
                            "patch",
                            "test_patch",
                            "FAIL_TO_PASS",
                            "PASS_TO_PASS",
                        )
                    },
                }
            )
    return result


def _verify_reference(task: dict, statement: str, *, offline: bool) -> None:
    """Selection-only GitHub title and PR reference check. No PR bytes enter a prompt."""
    case = task["case"]
    issue = task["issue"].rsplit("/", 1)[1]
    page = corpus.fetch(case + ".html", task["pull"], 8 << 20, offline=offline)
    ref = corpus.fetch(f"{case}.{issue}.ref", task["issue"], 8 << 20, offline=offline)
    desc = re.search(r'pr.description.copy_markdown" value="([^"]+)"', page.decode())
    title = re.search(r"<title>(.*?) · Issue #([0-9]+)", ref.decode(), re.DOTALL)

    def normalize(text: str) -> str:
        return re.sub("[^a-z0-9]", "", text.lower())

    if (
        not desc
        or not re.search(rf"(?:#|issues/){issue}\b", html.unescape(desc[1]))
        or not title
        or title[2] != issue
        or normalize(html.unescape(title[1])) != normalize(statement.splitlines()[0])
    ):
        raise ValueError(f"Unconfirmed title or issue reference for {case}")


def _tree_digest(raw: dict[str, bytes]) -> str:
    return corpus.digest(
        {path: corpus.digest(content) for path, content in raw.items()}
    )


def _verify_patches(raw: dict[str, bytes], row: dict) -> None:
    patch, tests = row["patch"], row["test_patch"]
    if not all(corpus.applies(raw, item) for item in (patch, tests, patch + tests)):
        raise ValueError(
            f"Reference or evaluator patch failed Git checks for {row['instance_id']}"
        )


def _spec(data: dict[str, dict]) -> dict:
    selection = json.loads(SELECTION.read_text())
    return {
        "dataset": corpus.REV,
        "parquet_sha256": corpus.PARQUET,
        "selection_sha256": corpus.digest(SELECTION.read_bytes()),
        "tasks": _tasks(selection, data),
    }


def freeze(*, offline: bool) -> None:
    data = corpus.dataset(offline=offline)
    spec = _spec(data)
    for task in spec["tasks"]:
        row = data[task["case"]]
        _verify_reference(task, row["problem_statement"], offline=offline)
        raw = corpus.snapshot(task, offline=offline)
        _verify_patches(raw, row)
        task["tree_sha256"] = _tree_digest(raw)
    with MANIFEST.open("x") as out:
        json.dump(spec, out, indent=2)
        out.write("\n")


def load_tasks(*, offline: bool = True) -> list[dict]:
    actual = json.loads(MANIFEST.read_text())
    expected = _spec(corpus.dataset(offline=offline))
    for task, pinned in zip(expected["tasks"], actual["tasks"], strict=True):
        if not re.fullmatch("[0-9a-f]{64}", pinned["tree_sha256"]):
            raise ValueError("Missing tree pin")
        task["tree_sha256"] = pinned["tree_sha256"]
    if expected != actual:
        raise ValueError("Frozen held-out manifest mismatch")
    return actual["tasks"]


def inputs(task: dict, *, offline: bool) -> tuple[str, dict[str, bytes]]:
    if task["split"] == "heldout":
        tasks = load_tasks(offline=offline)
    else:
        tasks, _ = corpus.manifest(offline=offline)
    if task not in tasks:
        raise ValueError("Unpinned task")
    statement = corpus.dataset(offline=offline)[task["case"]]["problem_statement"]
    prompt = _statement(statement, task.get("omit_lines", []))
    raw = corpus.snapshot(task, offline=offline)
    if task["split"] == "heldout" and (
        corpus.digest(prompt.encode()) != task["solver_sha256"]
        or _tree_digest(raw) != task["tree_sha256"]
    ):
        raise ValueError("Held-out input digest mismatch")
    return prompt, raw


def sample(raw: dict[str, bytes], query: str, *, improved: bool) -> dict[str, str]:
    files = {}
    sizes = {path: len(body) for path, body in raw.items()}
    for path in select(sizes, query, improved=improved):
        if b"\0" not in raw[path]:
            try:
                files[path] = raw[path].decode("utf8")
            except UnicodeError:
                continue
    return files


def solver_input(
    task: dict, *, offline: bool = True, improved: bool = True
) -> tuple[str, dict[str, str]]:
    prompt, raw = inputs(task, offline=offline)
    return prompt, sample(raw, prompt, improved=improved)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fetch", action="store_true", help="Download missing dataset and archives"
    )
    parser.add_argument(
        "--freeze", action="store_true", help="Create a new manifest once"
    )
    args = parser.parse_args()
    if args.freeze:
        freeze(offline=not args.fetch)
    tasks = load_tasks(offline=not args.fetch)
    data = corpus.dataset(offline=True)
    for task in tasks:
        _, raw = inputs(task, offline=not args.fetch)
        _verify_patches(raw, data[task["case"]])
    print(
        f"{len(tasks)} held-out tasks matched pins, Git accepted all three patch combinations."
    )
