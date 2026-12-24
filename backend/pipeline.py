"""Acquisition → mapping → retrieval → local evidence checks. No model needed."""

import asyncio
import hashlib
import sys
import time
from collections.abc import Callable
from pathlib import Path

import cache_manager as cache
import evidence
import localize
import provider
import retrieval
from contribution_drafter import check, eligible, pending
from ingestor import Ingestor, Problem
from telemetry import stage

VERSION = hashlib.sha256(
    b"".join(
        Path(__file__).with_name(f"{module}.py").read_bytes()
        for module in (
            "cartographer",
            "retrieval",
            "evidence",
            "ingestor",
            "pipeline",
            "provider",
            "contribution_drafter",
            "edit_checks",
            "solver",
            "structured_edits",
            "localize",
            "draft_review",
            "prompt_guard",
        )
    )
).hexdigest()
slots = asyncio.Semaphore(3)


def windows(files: dict, index: dict, query: str, sha: str, arm: str) -> list[dict]:
    with stage("retrieval", "mapping"):
        results = retrieval.rank(index, files, query, arm)
        if arm == "hybrid":
            results = localize.refine(files, index, results)
    with stage("verification", "retrieval") as span:
        items = [
            dict(w, sha=sha, kind="definition" if w["symbol"] else "excerpt", claim="")
            for w in results
        ]
        checked = evidence.check_all(files, index, sha, items)
        if any(w["status"] != "observed" for w in checked):
            span.set_attribute("outcome", "partial")
        return checked


def view(data: dict) -> dict:
    return dict(
        data["view"],
        analysis_id=data["analysis_id"],
        from_cache=data["from_cache"],
        revision=data["context"]["revision"],
    )


def query_for(issue: dict | None) -> str:
    return (
        issue["title"] + "\n" + issue["body"]
        if issue
        else "main entry point app index cli"
    )


async def analyze(
    repo: str,
    number: int | None,
    revision: str | None,
    arm: str,
    progress: Callable[[str], None],
    *,
    refresh: bool = False,
) -> dict:
    url = "https://github.com/" + repo
    with stage("analysis") as root:
        async with asyncio.timeout(100), slots, Ingestor() as github:
            progress("Checking repository visibility and resolving the revision")
            with stage("acquisition") as acquisition:
                sha, tree, issue = await github.resolve(repo, number, revision)
                root.set_attribute("target_sha", sha)
                acquisition.set_attribute("target_sha", sha)
                query = query_for(issue)
                context = {
                    "repo_url": url,
                    "sha": sha,
                    "tree": tree,
                    "revision": revision,
                    "issue": issue,
                    "visibility": "public",
                    "languages": "py-js-ts",
                    "parser": VERSION,
                    "runtime": sys.version.split()[0],
                    "mode": "issue" if issue else "repository",
                    "arm": arm,
                    "model": provider.configuration(),
                }
                data = (
                    None if refresh else await asyncio.to_thread(cache.match, context)
                )
                hit = data is not None
                root.set_attribute("cache_hit", hit)
                if not hit:
                    progress("Reading source files pinned to " + sha[:12])
                    with stage("tool.source", "acquisition", target=sha):
                        files, warnings, excluded = await github.sources(
                            repo,
                            sha,
                            tree,
                            query,
                            **({"improved": True} if arm == "hybrid" else {}),
                        )
            with stage("snapshot", "acquisition", target=sha):
                if data is None:
                    progress(f"Mapping {len(files)} source files")
                    with stage("mapping", "tool.source"):
                        index = await asyncio.to_thread(retrieval.build_index, files)
                    warnings.extend(index["skipped"])
                    if not index["files"]:
                        raise Problem(
                            "No source files could be indexed. Check file formats and syntax."
                        )
                    progress("Ranking candidates and checking citations")
                    started = time.monotonic()
                    results = await asyncio.to_thread(
                        windows, files, index, query, sha, arm
                    )
                    count = sum(w["status"] == "observed" for w in results)
                    can_draft = bool(
                        issue
                        and provider.enabled()
                        and any(
                            eligible(w["path"]) and w["status"] == "observed"
                            for w in results
                        )
                    )
                    reason = (
                        "Ready to draft."
                        if can_draft
                        else "Select an issue first."
                        if not issue
                        else "No model provider configured."
                        if not provider.enabled()
                        else "A cited Python implementation file is required."
                    )
                    checks = [
                        check(
                            "Citations",
                            "pass" if count and count == len(results) else "fail",
                            f"{count} of {len(results)} quotes matched. Behaviour remains unproven.",
                            started,
                        ),
                        check(
                            "Generated",
                            "not_run" if can_draft else "unavailable",
                            reason,
                        ),
                        check("Applies", "not_run", "No edit at analysis time."),
                        *pending(),
                    ]
                    summary = (
                        f"Ranked {len(results)} candidates from {len(index['files'])} indexed files. "
                        f"{index['unresolved']} calls have no resolved target. "
                        "Matches are leads for review. No repository code ran."
                    )
                    result = {
                        "repo_url": url,
                        "issue": issue,
                        "sha": sha,
                        "arm": arm,
                        "files": results,
                        "warnings": warnings,
                        "excluded": excluded,
                        "summary": summary,
                        "provider": can_draft,
                        "checks": checks,
                        "edges": index["edges"][:100],
                        "edge_count": len(index["edges"]),
                    }
                    data = {
                        "context": context,
                        "view": result,
                        "sources": files,
                        "index": index,
                    }
                else:
                    progress("Found an exact snapshot for " + sha[:12])
                key = await asyncio.to_thread(cache.save, data, hit)
                return view(dict(data, analysis_id=key, from_cache=hit))


def answer(data: dict, question: str) -> dict:
    ctx = data["context"]
    with stage("lookup", target=ctx["sha"]):
        ranked = windows(
            data["sources"], data["index"], question, ctx["sha"], ctx["arm"]
        )
        for item in ranked:
            item["reason"] = item["reason"].replace("in the issue", "in the question")
        found = [
            w
            for w in ranked
            if w["status"] == "observed" and not w["reason"].startswith("No matching")
        ]
        text = (
            f"Closest source match • {found[0]['claim']} {found[0]['reason']}. "
            "Read the cited lines to assess behaviour."
            if found
            else "Insufficient evidence in the indexed files."
        )
        return {"files": ranked, "answer": text}


def report(data: dict) -> str:
    result = view(data)
    rows = [
        "# Groundwork source review",
        "Immutable analysis before drafting. Later draft checks appear separately in the workbench.",
        result["repo_url"],
        result["sha"],
        result["summary"],
    ]
    for w in result["files"]:
        url = f"{result['repo_url']}/blob/{result['sha']}/{w['path']}#L{w['start']}-L{w['end']}"
        rows.extend(
            [
                f"## [{w['path']} L{w['start']}–{w['end']}]({url})",
                f"{w['status']} • {w['detail']}",
                "\n".join("    " + line for line in w["quote"].split("\n")),
            ]
        )
    rows.append("## Analysis checks")
    rows.extend(
        f"- {c['name']} — {c['status']}. {c['reason']}" for c in result["checks"]
    )
    rows.extend("    " + warning for warning in result["warnings"])
    return "\n\n".join(rows) + "\n"
