"""Refine hybrid Python evidence without changing file ranking."""

from __future__ import annotations

import ast
import warnings

from retrieval import Record, fingerprint, lines


def refine(files: dict[str, str], index: Record, windows: list[Record]) -> list[Record]:
    """Move a definition-only excerpt past a long docstring to editable code."""
    return [_body(files, index, w) for w in windows]


def _body(files: dict[str, str], index: Record, window: Record) -> Record:
    path = window["path"]
    symbol = window["symbol"]
    if (
        not (symbol and path.endswith(".py"))
        or "Traceback references line" in window["reason"]
    ):
        return window
    nodes = [
        node
        for node in index["nodes"]
        if node["path"] == path and node["qualified"] == symbol
    ]
    if len(nodes) != 1 or nodes[0]["type"] != "function":
        return window
    node = nodes[0]
    start, end = window["start"], window["end"]
    if not start <= node["line"] <= end < node["end"]:
        return window
    source = files[path]
    if fingerprint(source) != index["fingerprints"].get(path):
        return window
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", (SyntaxWarning, DeprecationWarning))
            tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError):
        return window
    for fn in ast.walk(tree):
        if (
            not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef))
            or fn.lineno != node["line"]
        ):
            continue
        if (
            len(fn.body) < 2
            or ast.get_docstring(fn, clean=False) is None
            or fn.body[1].lineno <= end
        ):
            return window
        rows = lines(source)
        if "\n".join(rows[start - 1 : end]) != window["quote"]:
            return window
        first = fn.body[1].lineno
        last = min(node["end"], first + (end - start))
        while last >= first:
            quote = "\n".join(rows[first - 1 : last])
            if len(quote) <= 6000:
                return dict(
                    window,
                    start=first,
                    end=last,
                    quote=quote,
                    symbol="",
                    reason=f"Implementation of {symbol} after docstring",
                )
            last -= 1
    return window
