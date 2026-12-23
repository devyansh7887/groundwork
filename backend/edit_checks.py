"""Conservative rejection checks for short edits. They do not establish correctness."""

import ast
import builtins
import symtable
import warnings
from collections import Counter, defaultdict

from retrieval import build_index


def effects(tree: ast.Module) -> Counter:
    """Keep return/yield statements and destinations of assignments in a small fix."""
    result = Counter()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Return, ast.Yield, ast.YieldFrom)):
            result[type(node).__name__] += 1
        if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            for target in (
                node.targets if isinstance(node, ast.Assign) else [node.target]
            ):
                result[ast.dump(target)] += 1
    return result


def links(path: str, text: str) -> set[tuple[str, str]]:
    index = build_index({path: text})
    if index["skipped"]:
        raise ValueError("Source complexity prevents safe static review.")
    return {
        (call["caller"], call["target"])
        for call in index["calls"]
        if call["caller"] and call["target"] and call["target_file"] == path
    }


def execution_sites(tree: ast.Module) -> tuple[int, Counter]:
    """A conservative veto for this one-line tool. This is not an execution sandbox."""
    calls = 0
    dynamic = Counter()
    for node in ast.walk(tree):
        if isinstance(node, ast.Expr) and isinstance(node.value, (ast.Call, ast.Await)):
            calls += 1
        if isinstance(node, (ast.Name, ast.Attribute)) and isinstance(
            node.ctx, ast.Load
        ):
            name = node.id if isinstance(node, ast.Name) else node.attr
            if name in {"__import__", "eval", "exec", "compile"}:
                dynamic[name] += 1
    return calls, dynamic


def placeholders(tree: ast.Module) -> Counter:
    """Count placeholder values and statements sharing one line, ignoring string contents."""
    result = Counter()
    lines = Counter()
    for node in ast.walk(tree):
        if isinstance(node, ast.stmt):
            lines[node.lineno] += 1
        if isinstance(node, ast.Constant) and node.value is Ellipsis:
            result["ellipsis"] += 1
        if isinstance(node, ast.Pass):
            result["pass"] += 1
    result["extra statements"] = sum(count - 1 for count in lines.values())
    return result


def unresolved(source: str) -> Counter:
    """Use the compiler's distinction between free variables and global references."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        warnings.simplefilter("ignore", DeprecationWarning)
        try:
            module = symtable.symtable(source, "<draft>", "exec")
        except (ValueError, SyntaxError, RecursionError):
            raise ValueError("Both versions must parse as Python.") from None
    available = set(vars(builtins)) | {
        item.get_name()
        for item in module.get_symbols()
        if item.is_assigned() or item.is_imported() or item.is_namespace()
    }
    pending = [(module, ())]
    missing = Counter()
    while pending:
        table, scope = pending.pop()
        for item in table.get_symbols():
            if (
                item.is_referenced()
                and item.is_global()
                and item.get_name() not in available
            ):
                missing[scope, item.get_name()] += 1
        for child in table.get_children():
            pending.append((child, (*scope, child.get_name())))
    return missing


def imports(tree: ast.Module) -> list[str]:
    return [
        ast.dump(node)
        for node in ast.walk(tree)
        if isinstance(node, (ast.Import, ast.ImportFrom))
    ]


def guard(
    old: ast.Module,
    new: ast.Module,
    path: str,
    source: str,
    revised: str,
    *,
    allow_imports: bool = False,
) -> None:
    # Operate on parsed copies. A multiline docstring can change far from its first line.
    for tree in (old, new):
        for node in ast.walk(tree):
            if (
                isinstance(
                    node,
                    (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef),
                )
                and ast.get_docstring(node, clean=False) is not None
            ):
                node.body.pop(0)
    if ast.dump(old) == ast.dump(new):
        raise ValueError(
            "No executable change. Comments, docstrings and formatting do not count."
        )
    if placeholders(new) - placeholders(old):
        raise ValueError(
            "No executable fix. Avoid placeholders or extra inline statements."
        )
    if effects(old) - effects(new):
        raise ValueError(
            "Lost return, yield or assignment. Preserve the surrounding statement."
        )
    old_calls, old_dynamic = execution_sites(old)
    new_calls, new_dynamic = execution_sites(new)
    if new_calls < old_calls:
        raise ValueError("Lost standalone call. Preserve the surrounding statement.")
    if new_dynamic - old_dynamic:
        raise ValueError("Avoid dynamic execution or imports in a review draft.")
    if imports(old) != imports(new) and not (allow_imports and safe_imports(old, new)):
        raise ValueError("Keep imports unchanged. Use the existing dependencies.")
    if unresolved(revised) - unresolved(source):
        raise ValueError("Unknown identifier. Use names available in this scope.")
    before, after = links(path, source), links(path, revised)
    graph = defaultdict(set)
    for caller, callee in after:
        graph[caller].add(callee)
    for caller, callee in after - before:
        pending = [callee]
        seen = set()
        while pending:
            current = pending.pop()
            if current == caller:
                raise ValueError(
                    "New call cycle within this file. Avoid introducing recursion."
                )
            if current not in seen:
                seen.add(current)
                pending.extend(graph[current] - seen)


def safe_imports(old: ast.Module, new: ast.Module) -> bool:
    """Allow a new top-level, used stdlib module without rebinding another name."""
    original, updated = Counter(imports(old)), Counter(imports(new))
    if original - updated:
        return False
    extra = updated - original
    allowed = {
        "math",
        "re",
        "datetime",
        "decimal",
        "functools",
        "itertools",
        "collections",
    }
    used = {
        n.id
        for n in ast.walk(new)
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)
    }
    previous = {n.id for n in ast.walk(old) if isinstance(n, ast.Name)}
    previous.update(
        n.name
        for n in ast.walk(old)
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
    )
    previous.update(
        n.asname or n.name.split(".")[0]
        for n in ast.walk(old)
        if isinstance(n, ast.alias)
    )
    for node in new.body:
        if not isinstance(node, ast.Import) or len(node.names) != 1:
            continue
        alias = node.names[0]
        if not alias.asname and alias.name in (allowed & used) - previous:
            extra.subtract([ast.dump(node)])
    return not +extra
