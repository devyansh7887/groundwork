"""Issue-to-source retrieval. All arms see the same bounded, immutable corpus."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from hashlib import sha256
from typing import Any

from cartographer import Cartographer
from ingestor import auxiliary

Record = dict[str, Any]

# Acquisition normally has tighter bounds. Keep direct/offline callers bounded too.
_MAX_FILES, _MAX_BYTES, _MAX_RECORDS = 512, 16 << 20, 60_000
_MAX_WINDOW, _MAX_CHARS = 40, 6000
_WORD = re.compile(r"\w+", re.UNICODE)
_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|_+")
_TRACE = re.compile(r"""file ["']([^"'\n]+)["'], line (\d{1,8})""")
_PATH = re.compile(r"(?<![\w@+./-])/?(?:[\w@+.-]+/)*[\w@+.-]+\.(?:py|tsx?|jsx?|[mc]js)\b")
_STOP_WORDS = """
a an and are as at be been but by can do does for from has have i if in is it my not of on
or should that the then this to using was when where which with would you py js ts tsx jsx
def class import return self true false none expected actual error issue bug
"""
_STOP = frozenset(_STOP_WORDS.split())


def lines(text: str) -> list[str]:
    """Count physical lines. Unicode paragraph separators are data in source."""
    rows = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    return rows[:-1] if rows[-1] == "" else rows


def fingerprint(text: str) -> str:
    return sha256(text.encode()).hexdigest()


def build_index(files: dict[str, str]) -> Record:
    index: Record = {
        "files": [],
        "nodes": [],
        "imports": [],
        "calls": [],
        "skipped": [],
        "fingerprints": {},
    }
    parser = Cartographer()
    total = records = 0
    for path, source in sorted(files.items()):
        if not source or not source.strip():
            index["skipped"].append(f"{path}: no content")
            continue
        if (
            len(index["files"]) >= _MAX_FILES
            or len(source) > _MAX_BYTES - total
            or records >= _MAX_RECORDS
        ):
            index["skipped"].append(f"{path}: repository budget")
            continue
        content = source.encode()
        if total + len(content) > _MAX_BYTES:
            index["skipped"].append(f"{path}: byte budget")
            continue
        parsed = parser.parse_file(path, content)
        if parsed.get("error"):
            index["skipped"].append(f"{path}: {parsed['error']}")
            continue
        total += len(content)
        index["files"].append(path)
        index["fingerprints"][path] = fingerprint(source)
        for kind in ("nodes", "imports", "calls", "blocked"):
            index.setdefault(kind, []).extend(parsed[kind])
            records += len(parsed[kind])
    parser.link(index)
    return index


def _tokens(text: str, simple: bool = False) -> Iterator[str]:
    for match in _WORD.finditer(text):
        raw = match[0]
        if len(raw) > 128:
            continue
        word = raw.casefold()
        if word not in _STOP and not word.isdecimal():
            yield word
        if not simple:
            for part in _CAMEL.split(raw):
                part = part.casefold()
                if len(part) > 1 and part != word and part not in _STOP:
                    yield part


@dataclass
class _Candidate:
    path: str
    counts: Counter[str]
    size: int
    nodes: list[Record]
    score: float = 0.0
    reason: str = ""
    focus: int = 0
    symbol: Record | None = None


def _score(
    file: _Candidate,
    query: str,
    weights: dict[str, float],
    avg: float,
    traces: list[tuple[str, str]],
    mentions: set[str],
    simple: bool,
) -> None:
    # Baseline uses distinct shared keywords, with no symbol, path or graph weighting.
    counts = file.counts
    if simple:
        file.score = len(counts)
    else:
        norm = 0.25 + 0.75 * file.size / avg
        file.score = sum(weights[t] * 2.2 * n / (n + 1.2 * norm) for t, n in counts.items())
        file.score += 3 * sum(weights[t] for t in sorted(set(_tokens(file.path))) if t in weights)
        best = 0.0
        for node in file.nodes:
            name = node["qualified"]
            match = 3 * sum(weights[t] for t in sorted(set(_tokens(name))) if t in weights)
            if "." in name and name.casefold() in query:
                match += 12
            if match > best:
                best = match
                file.symbol = node
        file.score += best
        path = file.path.casefold()
        if path in mentions or path.rsplit("/", 1)[-1] in mentions:
            file.score += 20 if path in mentions else 9
            file.reason = (
                "Path mentioned in the issue" if path in mentions else "Filename mentioned in the issue"
            )
        elif re.search(r"(^|/)(tests?/|test_)|_test\.py$", path):
            file.score *= 0.65
        for location, number in traces:
            if location == path or location.endswith("/" + path):
                file.focus = int(number)
                file.score += 30
                file.reason = f"Traceback references line {file.focus}"
                break
    if not file.reason:
        terms = sorted(counts, key=lambda t: (-weights[t], t))
        file.reason = (
            "Matched " + ", ".join(terms[:4])
            if terms
            else ("No matching terms · repository context" if query else "Repository source")
        )


def _propagate(index: Record, candidates: dict[str, _Candidate]) -> None:
    """One hop from lexical scores. Duplicate calls cannot compound the boost."""
    offers: dict[str, tuple[float, str, str]] = {}
    for edge in index["edges"]:
        source, target = edge["source"], edge["target"]
        if source not in candidates or target not in candidates:
            continue
        for parent, child, relation in [(source, target, "from"), (target, source, "to")]:
            gain = candidates[parent].score * (0.34 if edge["kind"] == "call" else 0.14)
            if gain > 0 and (child not in offers or gain > offers[child][0]):
                offers[child] = gain, parent, f"{edge['kind']} {relation}"
    for path, (gain, parent, relation) in offers.items():
        file = candidates[path]
        note = f"Static {relation} {parent}"
        file.reason = f"{file.reason} · {note}" if file.score else note
        file.score += gain


def _window(file: _Candidate, text: str, weights: dict[str, float], simple: bool) -> Record:
    rows = lines(text)
    focus = file.focus
    if not (1 <= focus <= len(rows)):
        # Locate error literals or call sites even deep in a large function.
        strongest = -1.0
        for number, row in enumerate(rows, 1):
            terms = set(_tokens(row, simple))
            relevance = sum(weights[t] for t in sorted(terms) if t in weights)
            if file.symbol and number == file.symbol["line"]:
                relevance *= 1.25
            if relevance > strongest:
                strongest, focus = relevance, number
        if strongest == 0:
            focus = (
                file.nodes[0]["line"]
                if file.nodes
                else next((n for n, row in enumerate(rows, 1) if row.strip()), 1)
            )
    scopes = [n for n in file.nodes if n["line"] <= focus <= n["end"]]
    scope = min(scopes, key=lambda n: n["end"] - n["line"], default=None)
    if scope and scope["end"] - scope["line"] < _MAX_WINDOW:
        start, end = scope["line"], scope["end"]
    else:
        start, end = max(1, focus - _MAX_WINDOW // 2), min(len(rows), focus + _MAX_WINDOW // 2 - 1)
    start = max(1, start - min(3, _MAX_WINDOW - (end - start + 1)))
    end = min(len(rows), start + _MAX_WINDOW - 1, end + 3)
    while end > start and len("\n".join(rows[start - 1 : end])) > _MAX_CHARS:
        if focus - start > end - focus:
            start += 1
        else:
            end -= 1
    symbol = scope["qualified"] if scope and start <= scope["line"] <= end else ""
    return {
        "path": file.path,
        "symbol": symbol,
        "start": start,
        "end": end,
        "quote": "\n".join(rows[start - 1 : end]),
        "reason": file.reason,
    }


def _issue_terms(query: str) -> dict[str, float]:
    """Boost the summary and API names. Environment dumps often match unrelated helpers."""
    rows = []
    for line in re.sub(r"<!--.*?-->", " ", query, flags=re.DOTALL).splitlines():
        heading = line.strip(" #*:\t").casefold()
        if rows and heading in {
            "environment",
            "environment info",
            "versions",
            "installed versions",
            "versions of packages",
            "system information",
            "pip list",
            "environment details",
        }:
            break
        rows.append(line)
    query = "\n".join(rows)[:3500]
    query = re.sub(r"--([\w-]{2,80})", lambda m: m[1].replace("-", "_"), query)
    title = query.partition("\n")[0][:260]
    identifiers = re.findall(r"(?<=[.`])\w{2,96}|\b\w{2,96}(?=\()", query)
    counts = Counter(t for t in _tokens(query) if t.strip("_") and t != "__init__")
    boosts = set(_tokens(title))
    api = set(_tokens(" ".join(identifiers)))
    ordered = sorted(counts, key=lambda t: (t not in boosts, t not in api, -counts[t]))
    return {
        term: 1 + 3 * (term in boosts) + 2 * (term in api) + min(1, (counts[term] - 1) / 3)
        for term in ordered[:192]
    }


def _focus(file: _Candidate, source: str, weights: dict[str, float]) -> int:
    """Return the best code line with nearby corroboration within a matching scope."""
    rows = lines(source)
    if 1 <= file.focus <= len(rows):
        return file.focus
    points = []
    docstring = ""
    for row in rows:
        stripped = row.lstrip()
        terms = sorted(set(_tokens(row)).intersection(weights))
        value = sum(weights[t] for t in terms)
        if not docstring and stripped.startswith(('"""', "'''")):
            docstring = stripped[:3]
            stripped = stripped[3:]
        if docstring:
            value *= 0.12
            if docstring in stripped:
                docstring = ""
        elif stripped.startswith(("#", "//", "*")):
            value *= 0.25
        points.append(value)
    if not any(points):
        return file.nodes[0]["line"] if file.nodes else 1
    symbol = file.symbol
    anchor = 0.0
    if symbol:
        anchor = sum(weights[t] for t in sorted(set(_tokens(symbol["qualified"])) & weights.keys()))

    def score(n: int) -> float:
        local = points[n] + 0.3 * sum(points[max(0, n - 4) : n + 5])
        if symbol and symbol["line"] <= n + 1 <= symbol["end"]:
            local += 2 * anchor
            if symbol["end"] - symbol["line"] >= _MAX_WINDOW and n + 1 == symbol["line"]:
                local *= 0.4
        return local

    return max(range(len(points)), key=score) + 1


def rank(
    index: Record, files: dict[str, str], query: str, arm: str = "lexical", limit: int = 8
) -> list[Record]:
    """Historic arms or hybrid title/API weighting with code-neighbourhood selection."""
    if arm not in {"keyword", "lexical", "graph", "hybrid"}:
        raise ValueError("Unknown retrieval arm")
    if not index["files"] or limit <= 0:
        return []
    simple = arm == "keyword"
    query = query[:16000]
    boosts = _issue_terms(query) if arm == "hybrid" else {}
    terms = set(boosts) if arm == "hybrid" else set(list(dict.fromkeys(_tokens(query, simple)))[:256])
    query = query.casefold()
    by_path: dict[str, list[Record]] = defaultdict(list)
    for node in index["nodes"]:
        by_path[node["path"]].append(node)
    frequency: Counter[str] = Counter()
    candidates: dict[str, _Candidate] = {}
    for path in index["files"]:
        if path not in files or fingerprint(files[path]) != index["fingerprints"][path]:
            continue
        counts = Counter(t for t in _tokens(files[path], simple) if t in terms)
        frequency.update(counts.keys())
        candidates[path] = _Candidate(path, counts, len(files[path]), by_path[path])
    n = len(candidates)
    if not n:
        return []
    weights = {t: 1.0 if simple else math.log(1 + (n + 0.5) / (frequency[t] + 0.5)) for t in terms}
    if arm == "hybrid":
        weights = {t: weight * boosts[t] for t, weight in weights.items()}
    avg = sum(c.size for c in candidates.values()) / n
    traces = _TRACE.findall(query)
    if arm == "hybrid":
        traces.extend(re.findall(r"(?:^|\s)([^\s\x22']{1,250}\.py):(\d{1,8})\b", query))
        traces = [(path.replace("\\", "/"), line) for path, line in traces[::-1]]
    mentions = set(_PATH.findall(query))
    mentions.update([p.rsplit("/", 1)[-1] for p in mentions])
    if arm == "hybrid":
        mentions.discard("__init__.py")
    for candidate in candidates.values():
        _score(candidate, query, weights, avg, traces, mentions, simple)
        if arm == "hybrid":
            path = candidate.path.lower()
            if auxiliary(path) or "/packages/" in path:
                candidate.score *= 0.3
            if candidate.focus:
                candidate.score += 100
            elif path in mentions or path.rsplit("/", 1)[-1] in mentions:
                candidate.score += 40
    if arm == "graph":
        _propagate(index, candidates)
    ordered = sorted(candidates.values(), key=lambda c: (-c.score, c.path))
    if arm == "hybrid":
        for candidate in ordered[:limit]:
            candidate.focus = _focus(candidate, files[candidate.path], weights)
    return [_window(c, files[c.path], weights, simple) for c in ordered[:limit]]
