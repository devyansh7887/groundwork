"""Draft routing, legacy one-line edits and local, byte-exact Git checks."""

import ast
import asyncio
import os
import subprocess
import tempfile
import time
import warnings
from difflib import unified_diff
from pathlib import Path

import provider
from edit_checks import guard
from ingestor import safe_path
from prompt_guard import sanitize_content
from telemetry import stage


def check(name: str, status: str, reason: str, started: float | None = None) -> dict:
    return {
        "name": name,
        "status": status,
        "reason": reason,
        "ms": round(1000 * (time.monotonic() - started), 2)
        if started is not None
        else None,
    }


def pending() -> list[dict]:
    return [
        check(
            name,
            "unavailable",
            "No vetted sandbox attached. Repository code was not run.",
        )
        for name in ("Bug reproduced", "Regression fixed", "Suite clean")
    ]


def eligible(path: str) -> bool:
    parts = path.lower().split("/")
    return (
        safe_path(path)
        and path.endswith(".py")
        and not {
            "tests",
            "test",
            "testing",
            "fixtures",
            "bench",
            "benchmarks",
        }.intersection(parts)
        and not parts[-1].startswith("test")
        and not parts[-1].endswith("_test.py")
        and parts[-1] not in {"conftest.py", "setup.py", "noxfile.py", "conf.py"}
    )


def make_patch(
    files: dict[str, str], windows: list[dict], edit: provider.Edit
) -> tuple[str, str]:
    path, before, after = edit.path, edit.before, edit.after
    if not path and not before and not after:
        raise ValueError("No complete edit. Use a shorter exact replacement.")
    if not eligible(path) or path not in files:
        raise ValueError("Choose a listed Python implementation file.")
    source = files[path]
    if (
        not before.strip()
        or len(before.encode()) + len(after.encode()) > 12000
        or "\0" in source + before + after
        or "\r" in before + after
    ):
        raise ValueError("A bounded, non-binary anchor is required.")
    newline = "\r\n" if "\r\n" in source else "\n"
    normalized = source.replace("\r\n", "\n")
    if "\r" in normalized or normalized.replace("\n", newline) != source:
        raise ValueError("Mixed line endings are unsupported.")
    if (
        normalized.find(before) < 0
        or normalized.find(before) != normalized.rfind(before)
        or not any(
            w["path"] == path
            and before in w["quote"]
            and w.get("status", "observed") == "observed"
            for w in windows
        )
    ):
        raise ValueError("Use one unique, verbatim anchor inside a cited window.")
    meaningful = [
        line.strip()
        for line in after.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    if not meaningful or all(
        line.split("#")[0].strip()
        in {"...", "pass", "raise NotImplementedError", "raise NotImplementedError()"}
        for line in meaningful
    ):
        raise ValueError(
            "No executable replacement. Comments and placeholders are insufficient."
        )
    revised = normalized.replace(before, after, 1).replace("\n", newline)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)
            warnings.simplefilter("ignore", DeprecationWarning)
            old = ast.parse(source)
            new = ast.parse(revised)
            # Compilation checks scope and control flow without importing or running the module.
            compile(new, "<draft>", "exec", dont_inherit=True)
    except (SyntaxError, ValueError, RecursionError):
        raise ValueError("Both versions must parse as Python.") from None
    # A literal or bare name in place of a statement can parse and apply while doing nothing.
    first_line = normalized.count("\n", 0, normalized.index(before)) + 1
    last_line = first_line + after.count("\n")
    for statement in ast.walk(new):
        if (
            isinstance(statement, ast.Expr)
            and first_line <= statement.lineno <= last_line
        ) and isinstance(statement.value, (ast.Constant, ast.Name, ast.Attribute)):
            raise ValueError(
                "No executable replacement. A bare value has no clear effect."
            )
    guard(old, new, path, source, revised)

    return diff_for(path, source, revised), revised


def diff_for(path: str, source: str, revised: str) -> str:
    def physical(text: str) -> list[str]:
        rows = text.split("\n")
        return [r + "\n" for r in rows[:-1]] + ([rows[-1]] if rows[-1] else [])

    delta = unified_diff(physical(source), physical(revised), f"a/{path}", f"b/{path}")
    patch = "".join(
        row if row.endswith("\n") else row + "\n\\ No newline at end of file\n"
        for row in delta
    )
    if len(patch.encode()) > 65536:
        raise ValueError("Diff exceeds 64 KiB.")
    return patch


def applies(path: str, source: str, patch: str, expected: str) -> bool:
    """Only invoked with a server-generated single-file patch. No hooks or repository execution."""
    return applies_all({path: source}, patch, {path: expected})


def applies_all(sources: dict[str, str], patch: str, expected: dict[str, str]) -> bool:
    """Only server-generated diffs, in a temporary directory outside the repo."""
    if (
        not sources
        or sources.keys() != expected.keys()
        or not all(map(safe_path, sources))
    ):
        return False
    with tempfile.TemporaryDirectory() as root:
        for path, source in sources.items():
            target = Path(root, path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.encode())
        env = {
            "PATH": os.defpath,
            "HOME": root,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CEILING_DIRECTORIES": str(Path(root).resolve().parent),
        }
        for flags in (["--check"], []):
            result = subprocess.run(
                ["git", "apply", "--whitespace=nowarn", *flags, "-"],
                input=patch.encode(),
                check=False,
                cwd=root,
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=4,
            )
            if result.returncode:
                return False
        actual = {
            p.relative_to(root).as_posix() for p in Path(root).rglob("*") if p.is_file()
        }
        return actual == set(expected) and all(
            Path(root, path).read_bytes() == text.encode()
            for path, text in expected.items()
        )


def model_input(windows: list[dict], issue: dict) -> dict:
    sources = []
    for w in windows:
        if not eligible(w["path"]) or w.get("status", "observed") != "observed":
            continue
        rows = w["quote"].split("\n")
        lines = "\n".join(
            f"{chr(65 + len(sources))}{n}|{sanitize_content(s)}"
            for n, s in enumerate(rows, w["start"])
        )
        sources.append({"path": w["path"], "lines": lines})
        if len(sources) >= 3:
            break
    if not sources:
        raise ValueError("No cited Python implementation file in this analysis.")
    return {
        "title": sanitize_content(issue["title"]),
        "body": sanitize_content(issue["body"][:6000]),
        "sources": sources,
    }


async def draft(
    files: dict[str, str],
    windows: list[dict],
    issue: dict,
    sha: str,
    *,
    repair: bool = True,
) -> dict:
    if provider.SOLVER == "structured":
        from solver import solve

        return await solve(files, windows, issue, sha, repair=repair)
    with stage("patching", "verification", target=sha) as run:
        payload = model_input(windows, issue)
        sent = {source["path"] for source in payload["sources"]}
        windows = [w for w in windows if w["path"] in sent]
        attempts = []
        for attempt in range(1 + int(repair)):
            generated = time.monotonic()
            try:
                edit, tokens = await provider.complete(payload)
            except provider.ProviderError as exc:
                if not attempts:
                    raise
                attempts.append(
                    {
                        "diff": "",
                        "error": str(exc),
                        "applies": False,
                        "tokens": None,
                        "provider_error": exc.code,
                    }
                )
                break
            delta, error, ok = "", None, False
            try:
                with stage("tool.edit", "model"):
                    delta, revised = await asyncio.to_thread(
                        make_patch, files, windows, edit
                    )
                generation = check(
                    "Generated",
                    "pass",
                    "Structured edit validated. Review the untested draft.",
                    generated,
                )
                started = time.monotonic()
                with stage("checks.apply", "tool.edit") as span:
                    try:
                        ok = await asyncio.to_thread(
                            applies, edit.path, files[edit.path], delta, revised
                        )
                        if not ok:
                            error = (
                                "Git rejected the patch or produced different bytes."
                            )
                            application = check("Applies", "fail", error, started)
                        else:
                            application = check(
                                "Applies",
                                "pass",
                                "Git applied the diff to pinned bytes and output matched.",
                                started,
                            )
                    except (OSError, subprocess.TimeoutExpired):
                        error = "Git is unavailable or timed out."
                        application = check("Applies", "unavailable", error, started)
                    span.set_attribute("outcome", application["status"])
            except ValueError as exc:
                error = str(exc)
                generation = check("Generated", "fail", error, generated)
                application = check("Applies", "not_run", "No valid edit.")
            attempts.append(
                {
                    "diff": delta,
                    "error": error,
                    "tokens": tokens,
                    "applies": ok,
                    "edit": edit.model_dump(),
                }
            )
            if ok or application["status"] == "unavailable":
                break
            payload["correction"] = (
                "Previous edit rejected. Choose a different complete line. " + error
            )
        run.set_attributes(
            {
                "outcome": "applied" if ok else "unvalidated",
                "retries": len(attempts) - 1,
            }
        )
        total = (
            None
            if any(a["tokens"] is None for a in attempts)
            else sum(a["tokens"] for a in attempts)
        )
        return {
            "attempts": attempts,
            "diff": delta if ok else "",
            "tokens": total,
            "usd": 0 if provider.MODE == "local" else None,
            "checks": [generation, application, *pending()],
        }
