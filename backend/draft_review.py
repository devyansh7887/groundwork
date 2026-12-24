"""Final public response policy, kept separate from frozen benchmark generation."""

from __future__ import annotations

import ast
import re
import textwrap

from contribution_drafter import check
from prompt_guard import sanitize_content

# A model has no authority to report a test or review outcome in the live flow.
OUTCOME = re.compile(
    r"\b(?:test\w*|pass(?:ed|es|ing)?|verifi\w*|confirmed|proven|guarantee\w*|"
    r"resolved|fixed|validated|approved|success\w*|regression[- ]free)\b",
    re.IGNORECASE,
)


def suspicious(code: str) -> bool:
    """Flag obvious redundant operations, including in multiline statement headers."""
    source = textwrap.dedent(code).strip()
    if source.endswith(":"):
        source += "\n    pass"
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError):
        # Edits can be fragments. Full-file syntax was checked by structured_edits.
        return False
    for node in ast.walk(tree):
        if isinstance(node, ast.BoolOp):
            for left, right in zip(node.values, node.values[1:], strict=False):
                if any(
                    isinstance(part, (ast.Call, ast.Await, ast.NamedExpr))
                    for part in ast.walk(left)
                ):
                    continue
                if ast.dump(left) == ast.dump(right):
                    return True
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "replace"
            and len(node.args) == 2
            and all(
                isinstance(a, ast.Constant) and isinstance(a.value, (str, bytes))
                for a in node.args
            )
            and node.args[0].value == node.args[1].value
        ):
            return True
    return False


def review(result: dict) -> None:
    """Suppress unsupported model assertions and withhold suspicious live downloads."""
    for attempt in result["attempts"]:
        edit = attempt.get("edit")
        if not edit or "summary" not in edit:
            continue
        summary = sanitize_content(edit["summary"])
        if OUTCOME.search(summary) or "[REDACTED" in summary:
            summary = (
                "Review the proposed changes against the cited source. No tests ran."
            )
        edit["summary"] = summary[:320]
    if not result.get("diff"):
        return
    last = result["attempts"][-1]
    changes = (last.get("edit") or {}).get("edits", [])
    if not any(suspicious(change["replacement"]) for change in changes):
        return
    reason = (
        "Draft withheld. A repeated condition or identical replacement needs review."
    )
    last.update(error=reason, reason="review_required")
    result["diff"] = ""
    result["checks"].append(check("Draft review", "fail", reason))
