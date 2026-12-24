"""Validate exact citations locally. Free text is never evidence of runtime behaviour."""

from __future__ import annotations

import re
from time import monotonic
from typing import Any

from retrieval import fingerprint, lines

Record = dict[str, Any]


def _unknown(item: Record, reason: str) -> Record:
    return dict(item, status="insufficient", detail=reason)


def _conflict(item: Record, reason: str) -> Record:
    return dict(item, status="contradicted", detail=reason)


def check(files: dict[str, str], index: Record, sha: str, item: Record) -> Record:
    """Only a locally generated statement about a definition or quote can be observed."""
    if not isinstance(item, dict):
        return _unknown({}, "Invalid citation.")
    if not re.fullmatch(r"[a-f0-9]{40}", sha) or item.get("sha") != sha:
        return _unknown(item, "Citation does not belong to this revision.")
    path, kind = item.get("path"), item.get("kind")
    if not isinstance(path, str) or not files.get(path):
        return _unknown(item, "File unavailable in this snapshot.")
    if index["fingerprints"].get(path) != fingerprint(files[path]):
        return _unknown(item, "File skipped or changed after indexing.")
    if kind not in ("excerpt", "definition", "behaviour"):
        return _unknown(item, "Unsupported check type.")
    start, end = item.get("start"), item.get("end")
    rows = lines(files[path])
    if type(start) is not int or type(end) is not int or not 1 <= start <= end <= len(rows):
        return _conflict(item, "Invalid line range for this file.")
    if not item.get("quote"):
        return _unknown(item, "No source excerpt supplied.")
    if item["quote"] != "\n".join(rows[start - 1 : end]):
        return _conflict(item, "Quote differs from the cited lines.")
    symbol = item.get("symbol")
    if kind == "definition" or symbol:
        if not isinstance(symbol, str) or not symbol:
            return _unknown(item, "No qualified symbol supplied.")
        nodes = [node for node in index["nodes"] if node["path"] == path]
        matches = [node for node in nodes if node["qualified"] == symbol]
        if not matches and any(node["name"] == symbol for node in nodes):
            return _unknown(item, "Use an exact qualified name to distinguish scopes.")
        if len(matches) > 1:
            return _unknown(item, "Multiple definitions have this qualified name.")
        if not matches:
            if kind == "behaviour":
                return _unknown(item, "No unique target for this inference.")
            return _conflict(item, "This symbol is not a parsed definition in this file.")
        if not start <= matches[0]["line"] <= end:
            return _conflict(item, "The definition starts outside the cited range.")
    canonical = (
        f"{path} defines {symbol} at line {matches[0]['line']}."
        if kind == "definition"
        else f"Source excerpt from {path}, lines {start}–{end}."
    )
    claim = item.get("claim")
    if kind == "behaviour" or (claim and claim != canonical):
        if not isinstance(claim, str) or not claim.strip():
            return _unknown(item, "Missing claim.")
        return dict(
            item,
            status="inferred",
            detail="The quotation matches. It does not establish this behaviour.",
        )
    return dict(
        item,
        claim=canonical,
        status="observed",
        detail="Revision, path, lines and quotation checked against the snapshot.",
    )


def check_all(
    files: dict[str, str],
    index: Record,
    sha: str,
    items: list[Record],
    limit: int = 64,
    timeout_s: float = 2.0,
) -> list[Record]:
    """Keep skipped and invalid claims in order and in the evaluation denominator."""
    deadline = monotonic() + timeout_s
    results = []
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            results.append(_unknown({}, "Invalid citation."))
        elif i >= limit:
            results.append(_unknown(item, "Claim review limit reached."))
        elif monotonic() >= deadline:
            results.append(_unknown(item, "Review timeout."))
        else:
            results.append(check(files, index, sha, item))
    return results
