"""Static source map. No source imports, compilation to bytecode or repository execution."""

from __future__ import annotations

import ast
import re
import threading
import warnings
from collections import defaultdict
from pathlib import PurePosixPath
from typing import Any

import tree_sitter_javascript
import tree_sitter_typescript
from tree_sitter import Language, Parser

Record = dict[str, Any]
_JS = Language(tree_sitter_javascript.language())
_TS = Language(tree_sitter_typescript.language_typescript())
_TSX = Language(tree_sitter_typescript.language_tsx())
_IGNORED = {".git", ".venv", "venv", "__pycache__", "node_modules", "vendor", "dist", "build"}
_MAX_FILE = 256 << 10
_MAX_FEATURES = 4096
_PARSE_LOCK = threading.Lock()


def _join(scope: str, name: str) -> str:
    return f"{scope}.{name}" if scope else name


def _define(data: Record, scope: str, name: str, kind: str, line: int, end: int) -> str:
    qualified = _join(scope, name)
    if len(qualified) > 400:
        raise ValueError("Excessive qualification")
    path = data["file"]
    data["nodes"].append(
        {
            "id": f"{path}:{qualified}@{line}",
            "name": name,
            "path": path,
            "qualified": qualified,
            "type": kind,
            "line": line,
            "end": end,
        }
    )
    return qualified


def _budget(data: Record) -> None:
    if sum(len(data[k]) for k in ("nodes", "calls", "imports", "blocked")) > _MAX_FEATURES:
        raise ValueError("File feature budget")


def _dotted(node: ast.expr) -> str:
    attrs = []
    while isinstance(node, ast.Attribute):
        attrs.append(node.attr)
        node = node.value
    return ".".join([node.id, *reversed(attrs)]) if isinstance(node, ast.Name) else ""


class _PythonMap(ast.NodeVisitor):
    def __init__(self, data: Record, text: str):
        self.data = data
        self.path = data["file"]
        self.scope = ""
        self.lines = text.split("\n")
        # Python's warning filters are process-global through 3.13. Serialize
        # changes and limit suppression to our own synthetic parse filename.
        with _PARSE_LOCK, warnings.catch_warnings():
            for kind in (SyntaxWarning, DeprecationWarning):
                warnings.filterwarnings("ignore", category=kind, module=r"^<groundwork-source>$")
            tree = ast.parse(text, filename="<groundwork-source>")
        self.visit(tree)

    def _definition(self, node: ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        _budget(self.data)
        kind = "class" if isinstance(node, ast.ClassDef) else "function"
        outer = self.scope
        for decorator in node.decorator_list:
            self.visit(decorator)
        if isinstance(node, ast.ClassDef):
            for base in node.bases:
                self.visit(base)
        else:
            # Defaults execute in the parent scope, not in the function body.
            for default in [*node.args.defaults, *node.args.kw_defaults]:
                if default is not None:
                    self.visit(default)
        self.scope = _define(
            self.data, outer, node.name, kind, node.lineno, node.end_lineno or node.lineno
        )
        if not isinstance(node, ast.ClassDef):
            args = node.args
            positional = [*args.posonlyargs, *args.args]
            for arg in [*positional, *args.kwonlyargs, args.vararg, args.kwarg]:
                if arg is not None:
                    self._block(arg.arg)
            if positional and positional[0].arg in {"self", "cls"}:
                self.data["nodes"][-1]["receiver"] = positional[0].arg
        for item in node.body:
            self.visit(item)
        self.scope = outer

    visit_ClassDef = visit_FunctionDef = visit_AsyncFunctionDef = _definition

    def _block(self, name: str) -> None:
        _budget(self.data)
        self.data["blocked"].append((self.path, self.scope, name))

    def visit_Name(self, node: ast.Name) -> None:
        if isinstance(node.ctx, (ast.Store, ast.Del)):
            self._block(node.id)

    def visit_Lambda(self, node: ast.Lambda) -> None:
        # A lambda is not an independently addressable declaration.
        outer = self.scope
        self.scope = _join(outer, f"<lambda@{node.lineno}>")
        for arg in [*node.args.args, *node.args.posonlyargs, *node.args.kwonlyargs]:
            self._block(arg.arg)
        self.visit(node.body)
        self.scope = outer

    def visit_Import(self, node: ast.Import | ast.ImportFrom) -> None:
        statement = self.lines[node.lineno - 1].strip()[:240]
        for alias in node.names:
            _budget(self.data)
            if isinstance(node, ast.ImportFrom):
                module = "." * node.level + (node.module or "")
                member = alias.name
                binding = alias.asname or alias.name
            else:
                module, member = alias.name, ""
                binding = alias.asname or alias.name.split(".")[0]
            self.data["imports"].append(
                {
                    "source": self.path,
                    "scope": self.scope,
                    "target_module": module,
                    "member": member,
                    "binding": binding,
                    "aliased": bool(alias.asname),
                    "line": node.lineno,
                    "statement": statement,
                }
            )

    visit_ImportFrom = visit_Import

    def visit_Call(self, node: ast.Call) -> None:
        _budget(self.data)
        callee = _dotted(node.func)
        self.data["calls"].append(
            {
                "caller_file": self.path,
                "caller": self.scope,
                "line": node.lineno,
                "callee": callee if len(callee) < 400 else "",
            }
        )
        self.generic_visit(node)


def _javascript(data: Record, content: bytes) -> None:
    """Named JS/TS definitions, imports and call sites. No dynamic dispatch inference."""
    path = data["file"]
    language = _TSX if path.endswith(".tsx") else _TS if path.endswith(".ts") else _JS
    root = Parser(language).parse(content).root_node
    if root.has_error:
        raise SyntaxError("Invalid JS/TS")
    stack = [(root, "")]
    while stack:
        node, scope = stack.pop()
        _budget(data)
        kind = node.type
        line = node.start_point.row + 1
        if kind == "variable_declarator":
            value = node.child_by_field_name("value")
            if value and value.type in {"arrow_function", "function_expression"}:
                kind = "function_declaration"
        if kind in {"class_declaration", "method_definition", "function_declaration"}:
            name = node.child_by_field_name("name")
            if name:
                scope = _define(data, scope, name.text.decode(), kind, line, node.end_point.row + 1)
        elif kind == "import_statement":
            source = node.child_by_field_name("source")
            if source:
                data["imports"].append(
                    {
                        "source": path,
                        "scope": scope,
                        "line": line,
                        "target_module": source.text.decode().strip("'\""),
                        "statement": node.text.decode()[:240],
                    }
                )
        elif kind == "call_expression":
            target = node.child_by_field_name("function")
            callee = target.text.decode() if target and target.end_byte - target.start_byte < 400 else ""
            data["calls"].append({"caller_file": path, "caller": scope, "callee": callee, "line": line})
        stack.extend((child, scope) for child in reversed(node.named_children))


def _module(path: str) -> str:
    name = path.removeprefix("src/").removesuffix(".py").replace("/", ".")
    return name.removesuffix(".__init__")


def _absolute(imp: Record) -> str:
    module = imp["target_module"]
    if not module.startswith("."):
        return module
    level = len(module) - len(module.lstrip("."))
    package = _module(imp["source"]).split(".")
    if not imp["source"].endswith("/__init__.py"):
        package.pop()
    if level > len(package):
        return ""
    return ".".join([*package[: len(package) - level + 1], *module[level:].split(".")]).rstrip(".")


class _Linker:
    """Resolve only unique declarations through explicit lexical bindings and imports."""

    def __init__(self, index: Record):
        self.modules = defaultdict(list)
        self.defs = defaultdict(list)
        self.imports = defaultdict(list)
        self.blocked = set(index.pop("blocked", []))
        self.edges: list[Record] = []
        for path in index["files"]:
            if path.endswith(".py"):
                self.modules[_module(path)].append(path)
        for node in index["nodes"]:
            self.defs[node["path"], node["qualified"]].append(node)
        for imp in index["imports"]:
            if not imp["source"].endswith(".py"):
                continue
            name = _absolute(imp)
            member = imp["member"]
            key = (imp["source"], imp["scope"], imp["binding"])
            if name and member and _join(name, member) in self.modules:
                name, member = _join(name, member), ""
            targets = self.modules.get(name, [])
            target = targets[0] if len(targets) == 1 else None
            self.imports[key].append((target, member, imp))
            if target and target != imp["source"]:
                self.edges.append(
                    {"source": imp["source"], "target": target, "kind": "import", "line": imp["line"]}
                )

    def _unique(self, path: str, name: str) -> Record | None:
        nodes = self.defs.get((path, name), [])
        return nodes[0] if len(nodes) == 1 else None

    def resolve(self, call: Record) -> Record | None:
        path, scope = call["caller_file"], call["caller"]
        if not path.endswith(".py") or not call["callee"]:
            return None
        base, _, attrs = call["callee"].partition(".")
        while True:
            container = self._unique(path, scope)
            parent = scope.rpartition(".")[0]
            if container and container.get("receiver") == base:
                owner = self._unique(path, parent)
                if attrs and owner and owner["type"] == "class":
                    return self._unique(path, _join(parent, attrs))
                return None
            # Python method closures don't inherit the class namespace.
            if not container or container["type"] != "class" or scope == call["caller"]:
                key = (path, scope, base)
                if key in self.blocked:
                    return None
                bound = self.imports.get(key, [])
                local = _join(scope, base)
                if (path, local) in self.defs:
                    if bound or not self._unique(path, local):
                        return None
                    return self._unique(path, _join(scope, call["callee"]))
                if bound:
                    if len(bound) != 1 or bound[0][0] is None:
                        return None
                    target, member, imp = bound[0]
                    # import pkg.mod binds pkg. Strip only that exact dotted prefix.
                    module = imp["target_module"]
                    if not imp["member"] and not imp["aliased"] and "." in module:
                        if not call["callee"].startswith(module + "."):
                            return None
                        attrs = call["callee"][len(module) + 1 :]
                    return self._unique(target, _join(member, attrs) if attrs else member)
            if not scope:
                return None
            scope = parent


class Cartographer:
    @staticmethod
    def determine_language(file_path: str) -> str:
        if file_path.endswith(".py"):
            return "Python"
        if file_path.endswith((".ts", ".tsx")):
            return "TypeScript"
        if file_path.endswith((".js", ".mjs", ".jsx", ".cjs")):
            return "JavaScript"
        return "Unknown"

    @staticmethod
    def count_stats(file_path: str, content_str: str) -> dict[str, int]:
        """Approximate counters retained for existing consumers."""
        lines = content_str.splitlines()
        sloc = sum(
            bool(line.strip()) and not line.lstrip().startswith(("#", "//", "/*", "*")) for line in lines
        )
        count = len(
            re.findall(r"^(?:export )?(?:async )?(?:def|class|function) \w+", content_str, re.MULTILINE)
        )
        return {"sloc": sloc, "total_lines": len(lines), "public_functions": count}

    def parse_file(self, file_path: str, content: bytes) -> Record:
        language = self.determine_language(file_path)
        data = {
            "file": file_path,
            "language": language,
            "nodes": [],
            "imports": [],
            "calls": [],
            "blocked": [],
        }
        path = PurePosixPath(file_path)
        if (
            path.is_absolute()
            or ".." in path.parts
            or "\\" in file_path
            or _IGNORED.intersection(path.parts)
            or file_path.endswith(".min.js")
        ):
            return dict(data, error="excluded path")
        if language == "Unknown":
            return dict(data, error="unsupported language")
        if not content or len(content) > _MAX_FILE or b"\0" in content:
            return dict(data, error="empty, binary or oversized file")
        try:
            text = content.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
            if any(len(row) > 4000 for row in text.split("\n")):
                return dict(data, error="long line limit")
            if language == "Python":
                _PythonMap(data, text)
            else:
                _javascript(data, text.encode())
        except (SyntaxError, ValueError, RecursionError, OverflowError):
            return {
                "file": file_path,
                "language": language,
                "nodes": [],
                "imports": [],
                "calls": [],
                "blocked": [],
                "error": "parse error or complexity limit",
            }
        return data

    @staticmethod
    def link(index: Record) -> None:
        linker = _Linker(index)
        index["unresolved"] = 0
        for call in index["calls"]:
            node = linker.resolve(call)
            call.update(target_file=node and node["path"], target=node and node["qualified"])
            if not node:
                index["unresolved"] += 1
            elif call["caller_file"] != node["path"]:
                linker.edges.append(
                    {
                        "source": call["caller_file"],
                        "target": node["path"],
                        "kind": "call",
                        "line": call["line"],
                    }
                )
        index["edges"] = linker.edges
