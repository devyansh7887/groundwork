"""Read a bounded public GitHub snapshot. No checkout, branch-based reads or redirects."""

import asyncio
import hashlib
import json
import re
from collections import Counter
from urllib.parse import quote

import httpx

URL = re.compile(
    r"https://github\.com/([A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?)/"
    r"([a-zA-Z0-9_.-]{1,100})(?:/issues/([1-9][0-9]{0,9}))?/?"
)
SHA = re.compile(r"[0-9a-f]{40}")
SKIP = {
    "node_modules",
    "build",
    "dist",
    "venv",
    "vendor",
    "out",
    "target",
    "__pycache__",
    "third_party",
}
EXT = (".py", ".js", ".jsx", ".tsx", ".ts", ".mjs", ".cjs")
MAX_FILE = 128 * 1024
INDEX_FILE = 256 * 1024  # Cartographer's upper bound, still within the 4 MiB total.


class Problem(Exception):
    """Only developer-authored messages may reach the API."""

    def __init__(self, message: str, code: int = 422):
        super().__init__(message)
        self.code = code


def parse_url(url: str) -> tuple[str, int | None]:
    m = URL.fullmatch(url)
    if not m or not m[2].strip(".") or m[2].endswith(".git") or "--" in m[1]:
        raise ValueError("Expected a public GitHub repository or issue URL.")
    return f"{m[1]}/{m[2]}".lower(), int(m[3]) if m[3] else None


def safe_path(path: str) -> bool:
    return bool(
        re.fullmatch(r"[a-zA-Z0-9_@+.-][a-zA-Z0-9_@+./-]{0,239}", path)
        and all(
            p
            and not p.startswith((".", "-"))
            and not p.endswith(".")
            and p.lower() not in SKIP
            for p in path.split("/")
        )
    )


def auxiliary(path: str) -> bool:
    """Defer test fixtures, benchmarks and examples unless explicitly referenced."""
    return bool(
        re.search(
            r"(^|/)(tests?|testing|testing_utilities|doc[s]?|examples?|benchmarks?|asv_bench|scripts?|fixtures|ci)/"
            r"|(^|/)(conftest\.py|test_|.*_test\.py)|\.(?:test|spec)\.[jt]sx?$",
            path.lower(),
        )
    )


def select(sizes: dict[str, int], query: str, *, improved: bool = False) -> list[str]:
    """Historical path sampling or production-first selection within the same byte budget."""
    if improved:
        query = query[:16000]
    hints = set(re.findall(r"[a-z0-9]{3,}", query.lower()))
    title = set(re.findall(r"[a-z0-9]{3,}", query.split("\n", 1)[0].lower()))
    mentions = set(
        re.findall(r"[\w@+.-]{1,240}\.(?:py|tsx?|jsx?|[mc]js)\b", query.lower())
    )

    def priority(path: str) -> tuple:
        parts = set(re.findall(r"[a-z0-9]{3,}", path.lower()))
        if improved:
            base = path.rsplit("/", 1)[-1].lower()
            name = set(re.findall(r"[a-z0-9]{3,}", base))
            matched = len(parts & hints) + 3 * len(title & name) + len(hints & name)
            return (
                base not in mentions,
                auxiliary(path),
                -matched,
                -min(sizes[path], 32 << 10),
                path.count("/"),
                path,
            )
        tests = "tests" in parts or "test" in parts
        return (-len(hints & parts), tests, path.count("/"), path)

    remaining = 4 * 1024 * 1024
    chosen = []
    for path in sorted(sizes, key=priority):
        if (
            path.endswith(EXT)
            and not path.endswith((".min.js", ".d.ts"))
            and safe_path(path)
            and 0 < sizes[path] <= min(INDEX_FILE if improved else MAX_FILE, remaining)
        ):
            chosen.append(path)
            remaining -= sizes[path]
            if len(chosen) == 128:
                break
    return chosen


class Ingestor:
    def __init__(self, transport: httpx.AsyncBaseTransport | None = None):
        self.client = httpx.AsyncClient(
            transport=transport,
            timeout=12,
            follow_redirects=False,
            headers={
                "User-Agent": "Groundwork-read-only",
                "Accept-Encoding": "identity",
            },
        )

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        await self.client.aclose()

    async def read(self, url: str, cap: int) -> bytes:
        for attempt in range(2):
            try:
                async with self.client.stream("GET", url) as res:
                    if res.status_code in (403, 429):
                        raise Problem(
                            "GitHub refused access or rate limited this request. Try again later.",
                            429,
                        )
                    if res.status_code == 404:
                        raise Problem(
                            "Public repository, issue or revision not found.", 404
                        )
                    if res.status_code != 200:
                        if res.status_code < 500:
                            raise Problem(
                                "GitHub rejected the target. Check the canonical URL and revision."
                            )
                        raise Problem("GitHub is temporarily unavailable.", 503)
                    data = bytearray()
                    async for chunk in res.aiter_bytes(chunk_size=65536):
                        if len(data) + len(chunk) > cap:
                            raise Problem("GitHub response exceeds analysis limits.")
                        data.extend(chunk)
                    return bytes(data)
            except httpx.TransportError as exc:
                if attempt:
                    raise Problem(
                        "GitHub request timed out or lost connection. Retry the analysis.",
                        504,
                    ) from exc
                await asyncio.sleep(0.3)
        raise AssertionError("unreachable")

    async def api(self, repo: str, route: str = "") -> dict:
        try:
            obj = json.loads(
                await self.read(
                    f"https://api.github.com/repos/{repo}{route}", 12 * 1024**2
                )
            )
            if isinstance(obj, dict):
                return obj
        except (ValueError, RecursionError):
            pass
        raise Problem("Invalid metadata from GitHub.", 502)

    async def resolve(
        self, repo: str, number: int | None, revision: str | None
    ) -> tuple[str, str, dict | None]:
        meta = await self.api(repo)
        if (
            meta.get("private") is not False
            or meta.get("visibility") != "public"
            or meta.get("full_name", "").lower() != repo
        ):
            raise Problem("Use the canonical URL of a public GitHub repository.")
        ref = revision or meta.get("default_branch")
        if not ref or ref in (".", "..") or (revision and not SHA.fullmatch(revision)):
            raise Problem("Expected a full commit SHA or valid default branch.")
        commit = await self.api(repo, "/commits/" + quote(ref, safe=""))
        sha = commit.get("sha", "")
        tree = commit.get("commit", {}).get("tree", {}).get("sha", "")
        if (
            not SHA.fullmatch(sha)
            or not SHA.fullmatch(tree)
            or (revision and revision != sha)
        ):
            raise Problem("GitHub returned an unexpected revision.", 502)
        issue = None
        if number:
            raw = await self.api(repo, f"/issues/{number}")
            if (
                "pull_request" in raw
                or raw.get("number") != number
                or raw.get("repository_url", "").lower()
                != f"https://api.github.com/repos/{repo}"
            ):
                raise Problem(
                    "Expected a matching issue. Pull requests are unsupported."
                )
            issue = {
                "number": number,
                "title": raw["title"],
                "body": raw.get("body") or "",
            }
        return sha, tree, issue

    async def sources(
        self, repo: str, sha: str, tree: str, query: str, *, improved: bool = False
    ) -> tuple[dict[str, str], list[str], dict]:
        manifest = await self.api(repo, f"/git/trees/{tree}?recursive=1")
        if manifest.get("sha") != tree or not isinstance(manifest.get("tree"), list):
            raise Problem("GitHub returned the wrong source tree.", 502)
        blobs = {
            row["path"]: row for row in manifest["tree"] if row.get("type") == "blob"
        }
        sizes = {
            p: row["size"]
            for p, row in blobs.items()
            if row.get("mode") in ("100644", "100755")
        }
        paths = select(sizes, query, improved=improved)
        max_file = INDEX_FILE if improved else MAX_FILE
        warnings = []
        if manifest.get("truncated"):
            warnings.append("GitHub truncated this tree. Files may be missing.")
        excluded = Counter()
        for path in blobs.keys() - set(paths):
            if not path.endswith(EXT):
                excluded["other formats"] += 1
            elif sizes.get(path, 0) > max_file:
                excluded["oversize"] += 1
            elif (
                not safe_path(path)
                or path not in sizes
                or path.endswith((".min.js", ".d.ts"))
            ):
                excluded["excluded paths or links"] += 1
            else:
                excluded["empty or outside sample"] += 1

        async def download(path: str) -> tuple[str, str | None]:
            try:
                raw = await self.read(
                    f"https://raw.githubusercontent.com/{repo}/{sha}/{quote(path)}",
                    max_file,
                )
                digest = hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest()
                if (
                    digest != blobs[path]["sha"]
                    or len(raw) != sizes[path]
                    or b"\x00" in raw
                ):
                    return path, None
                return path, raw.decode("utf-8")
            except (UnicodeError, Problem) as exc:
                if isinstance(exc, Problem) and exc.code == 429:
                    raise
                return path, None

        files = {}
        for offset in range(0, len(paths), 6):
            batch = paths[offset : offset + 6]
            results = await asyncio.gather(
                *(download(p) for p in batch), return_exceptions=True
            )
            for result in results:
                if isinstance(result, BaseException):
                    raise result
                path, text = result
                if text:
                    files[path] = text
                else:
                    warnings.append(
                        f"Skipped {path} (unavailable, non-text or blob mismatch)."
                    )
        if not files:
            raise Problem(
                "No readable Python, JavaScript or TypeScript source at this revision."
            )
        if excluded["oversize"] or excluded["empty or outside sample"]:
            warnings.append(
                "Partial analysis. Some source files exceed the size or sample limit."
            )
        return files, warnings, dict(sorted(excluded.items()))
