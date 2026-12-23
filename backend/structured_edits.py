"""Constrain model actions to the exact lines reviewed in this request."""

import ast
import re
import textwrap
import warnings
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from contribution_drafter import diff_for, eligible
from edit_checks import guard
from prompt_guard import sanitize_content
from retrieval import lines


class Change(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    start: str
    end: str
    replacement: str


class Proposal(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    action: Literal["edit", "inspect", "abstain"]
    summary: str = Field(max_length=320)
    edits: list[Change] = Field(max_length=4)


@dataclass(frozen=True)
class Window:
    sha: str
    path: str
    start: int
    rows: tuple[str, ...]
    symbol: str | None

    def render(self, key: str) -> str:
        numbered = "\n".join(
            f"{key}{n}|{sanitize_content(text)}"
            for n, text in enumerate(self.rows, self.start)
        )
        return f"{self.path}\n{numbered}"


def observed(files: dict[str, str], windows: list[dict], sha: str) -> list[Window]:
    if not re.fullmatch("[0-9a-f]{40}", sha):
        raise ValueError("Missing revision.")
    valid: list[Window] = []
    for win in windows[:8]:
        path = win["path"]
        if (
            not eligible(path)
            or path not in files
            or win.get("status") != "observed"
            or win.get("sha") != sha
        ):
            continue
        rows = lines(files[path])
        start, end = win.get("start"), win.get("end")
        if (
            type(start) is not int
            or type(end) is not int
            or not 1 <= start <= end <= len(rows)
        ):
            continue
        excerpt = tuple(rows[start - 1 : end])
        if win.get("quote") == "\n".join(excerpt):
            valid.append(Window(sha, path, start, excerpt, win.get("symbol")))
    return valid


def anchors(context: dict[str, Window]) -> dict[str, tuple[str, int]]:
    return {
        f"{key}{i}": (key, i)
        for key, w in context.items()
        for i, row in enumerate(w.rows, w.start)
        if row.strip()
        and not row.lstrip().startswith("#")
        and sanitize_content(row) == row
    }


def schema(context: dict[str, Window]) -> dict:
    spec = Proposal.model_json_schema()
    for field in ("start", "end"):
        spec["$defs"]["Change"]["properties"][field]["enum"] = list(anchors(context))
    return spec


def validate(path: str, old: str, new: str) -> ast.Module:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)
            warnings.simplefilter("ignore", DeprecationWarning)
            before, after = ast.parse(old), ast.parse(new)
            compile(after, "<draft>", "exec", dont_inherit=True)
    except SyntaxError as exc:
        raise ValueError(
            f"Both versions must parse as Python. Syntax failure near line {exc.lineno}. "
            "Select a complete statement. Preserve indentation, brackets and colons."
        ) from None
    except (ValueError, RecursionError, OverflowError):
        raise ValueError(
            "Both versions must parse as Python. Check indentation and line IDs."
        ) from None

    def risky(tree: ast.Module) -> Counter:
        result = Counter()
        for node in ast.walk(tree):
            if isinstance(node, ast.Expr) and isinstance(
                node.value, (ast.Name, ast.Attribute, ast.Constant)
            ):
                result["bare"] += 1
            if isinstance(node, (ast.Name, ast.Attribute)):
                name = node.id if isinstance(node, ast.Name) else node.attr
                if name in {
                    "open",
                    "exit",
                    "quit",
                    "system",
                    "popen",
                    "Popen",
                    "subprocess",
                    "unlink",
                    "breakpoint",
                    "__builtins__",
                    "__subclasses__",
                    "__globals__",
                    "socket",
                    "rmtree",
                }:
                    result[name] += 1
        return result

    if risky(after) - risky(before):
        raise ValueError("Unsafe primitive or bare statement in the change.")

    def safeguards(tree: ast.Module) -> Counter:
        return Counter(
            type(node)
            for node in ast.walk(tree)
            if isinstance(
                node,
                (ast.Raise, ast.Assert, ast.ExceptHandler, ast.With, ast.AsyncWith),
            )
        )

    if safeguards(before) - safeguards(after):
        raise ValueError(
            "Lost exception, assertion or context manager. Preserve existing safeguards."
        )

    def declarations(tree: ast.Module) -> Counter:
        return Counter(
            (
                type(node),
                node.name,
                tuple(ast.dump(d) for d in node.decorator_list),
                tuple(ast.dump(b) for b in node.bases)
                if isinstance(node, ast.ClassDef)
                else ast.dump(node.args),
            )
            for node in ast.walk(tree)
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
        )

    if declarations(before) != declarations(after):
        raise ValueError("Preserve function and class declarations.")
    guard(before, after, path, old, new, allow_imports=True)
    return before


def build(
    files: dict[str, str], context: dict[str, Window], proposal: Proposal
) -> tuple[str, dict[str, str], list[dict]]:
    """One immutable base per batch. A replacement can retain its anchor to insert."""
    if proposal.action != "edit" or not proposal.edits or not proposal.summary.strip():
        raise ValueError("Missing edit and supporting summary.")
    indexes = anchors(context)
    ranges: dict[str, list[tuple[int, int, list[str]]]] = defaultdict(list)
    citations = []
    for change in proposal.edits:
        if change.start not in indexes or change.end not in indexes:
            raise ValueError("Unseen line. Select endpoints from the listed code.")
        key, start = indexes[change.start]
        last_key, end = indexes[change.end]
        if key != last_key or not start <= end < start + 32:
            raise ValueError("Invalid range. Select ordered lines within one file.")
        win = context[key]
        old = win.rows[start - win.start : end - win.start + 1]
        quote = "\n".join(old)
        if sanitize_content(quote) != quote or "[REDACTED" in quote:
            raise ValueError("Redacted text cannot be edited.")
        if (
            not eligible(win.path)
            or tuple(lines(files[win.path])[start - 1 : end]) != old
        ):
            raise ValueError("Stale anchor. Reload the snapshot.")
        if any(not (b < start or a > end) for a, b, _ in ranges[win.path]):
            raise ValueError(
                "Duplicate or overlapping edits. Merge changes into one range."
            )
        replacement = change.replacement.strip("\n")
        if any(
            c in replacement
            for c in (
                "\0",
                "\r",
                "\x0c",
                "\u202e",
                "\u2066",
                "\u2067",
                "\u2068",
                "[REDACTED",
            )
        ):
            raise ValueError("Invalid replacement characters.")
        indent = old[0][: len(old[0]) - len(old[0].lstrip())]
        added = (
            textwrap.indent(textwrap.dedent(replacement), indent).split("\n")
            if replacement.strip()
            else []
        )
        if len(added) > 40 or added == list(old):
            raise ValueError("Unchanged or oversized replacement.")
        ranges[win.path].append((start, end, added))
        citations.append(
            {
                "path": win.path,
                "start": start,
                "end": end,
                "quote": quote,
                "sha": win.sha,
                "kind": "excerpt",
                "status": "observed",
            }
        )
    if len(ranges) > 2 or len({p.lower() for p in ranges}) != len(ranges):
        raise ValueError("Only two distinct implementation files per correction.")
    expected = {}
    patch = ""
    for path, changes in sorted(ranges.items()):
        source = files[path]
        newline = "\r\n" if "\r\n" in source else "\n"
        if (
            "\0" in source
            or "\r" in source.replace("\r\n", "")
            or source.replace("\r\n", "\n").replace("\n", newline) != source
        ):
            raise ValueError("Binary or mixed line endings are unsupported.")
        rows = lines(source)
        for start, end, added in sorted(changes, reverse=True):
            rows[start - 1 : end] = added
        updated = newline.join(rows) + (newline if source.endswith("\n") else "")
        if not updated.strip():
            raise ValueError("Empty file rejected.")
        tree = validate(path, source, updated)
        for citation in citations:
            if citation["path"] == path:
                scopes = sorted(
                    (n.lineno, n.name)
                    for n in ast.walk(tree)
                    if isinstance(
                        n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
                    )
                    and n.lineno <= citation["start"] <= citation["end"] <= n.end_lineno
                )
                citation["enclosing_symbol"] = (
                    ".".join(name for _, name in scopes) or None
                )
        expected[path] = updated
        patch += diff_for(path, source, updated)
    if len(patch.encode()) > 65536:
        raise ValueError("Diff exceeds 64 KiB.")
    return patch, expected, citations
