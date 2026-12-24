"""Pin SWE-bench Verified inputs. Never import, install or extract a target repository."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import stat
import subprocess
import tempfile
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs" / "benchmark"
CACHE = ROOT / ".local" / "bench"
REV = "c104f840cc67f8b6eec6f759ebc8b2693d585d4a"
PARQUET = "a45b1fe4e2f0c8390b2b2938ac83e92ed5979000856808f3679c07812e9e6dcd"
DATA_URL = f"https://huggingface.co/datasets/princeton-nlp/SWE-bench_Verified/resolve/{REV}/data/test-00000-of-00001.parquet"
CHECKER = "gw-swe-v1"


def digest(value: object) -> str:
    if not isinstance(value, bytes):
        value = json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        ).encode()
    return hashlib.sha256(value).hexdigest()


def fetch(name: str, url: str, limit: int, *, offline: bool) -> bytes:
    path = CACHE / name
    if path.exists():
        if path.stat().st_size > limit:
            raise ValueError("oversized cache entry")
        return path.read_bytes()
    if offline:
        raise FileNotFoundError(name)
    with urlopen(
        url, timeout=90
    ) as response:  # only fixed, trusted dataset and codeload URLs
        body = response.read(limit + 1)
        if len(body) > limit:
            raise ValueError("oversized download")
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)
    return body


def dataset(*, offline: bool) -> dict[str, dict]:
    import duckdb  # optional CLI dependency

    if digest(fetch("data.parquet", DATA_URL, 3_000_000, offline=offline)) != PARQUET:
        raise ValueError("wrong SWE-bench Verified release")
    with duckdb.connect(config={"autoinstall_known_extensions": False}) as conn:
        query = conn.execute(
            "SELECT * EXCLUDE(hints_text) FROM read_parquet(?)",
            [str(CACHE / "data.parquet")],
        )
        columns = [x[0] for x in query.description]
        return {
            row["instance_id"]: row
            for row in (dict(zip(columns, values)) for values in query.fetchall())
        }


def tasks(data: dict[str, dict]) -> list[dict]:
    selection = json.loads((DOCS / "selection.json").read_text())
    result = []
    for n in range(max(map(len, selection.values()))):
        for repo, pairs in selection.items():
            if n >= len(pairs):
                continue
            pr, issue = pairs[n]
            case = repo.replace("/", "__") + "-" + str(pr)
            row = data[case]
            counts = {
                k: len(json.loads(row[k])) for k in ("FAIL_TO_PASS", "PASS_TO_PASS")
            }
            if not min(counts.values()) or repo != row["repo"] or not row["test_patch"]:
                raise ValueError(case)
            result.append(
                {
                    "case": case,
                    "split": "pilot" if n == 0 else "locked",
                    "issue": f"https://github.com/{repo}/issues/{issue}",
                    "pull": f"https://github.com/{repo}/pull/{pr}",
                    "repo": repo,
                    "sha": row["base_commit"],
                    "env_setup": row["environment_setup_commit"],
                    "version": row["version"],
                    "fail_to_pass": counts["FAIL_TO_PASS"],
                    "pass_to_pass": counts["PASS_TO_PASS"],
                    "hashes": {
                        k: digest(row[k].encode())
                        for k in (
                            "problem_statement",
                            "patch",
                            "test_patch",
                            "FAIL_TO_PASS",
                            "PASS_TO_PASS",
                        )
                    },
                }
            )
    if len({r["issue"] for r in result}) != len(result) or len(
        {r["case"] for r in result}
    ) != len(result):
        raise ValueError("duplicate issue or PR")
    return result


def manifest(
    *, offline: bool, write: bool = False
) -> tuple[list[dict], dict[str, dict]]:
    data = dataset(offline=offline)
    rows = tasks(data)
    spec = {
        "dataset": REV,
        "parquet_sha256": PARQUET,
        "check": CHECKER,
        "tasks": rows,
        "budget_seconds": 120,
        "ranking_limit": 8,
        "repeats": [0],
        "arms": {"baseline": "keyword", "groundwork": "graph", "no_graph": "lexical"},
    }
    path = DOCS / "manifest.json"
    if write:
        with path.open("x") as handle:
            json.dump(spec, handle, indent=2)
            handle.write("\n")
    elif spec != json.loads(path.read_text()):
        raise ValueError("frozen manifest mismatch")
    return rows, data


def safe(path: str) -> bool:
    return all(
        part not in ("", ".", "..")
        and not part.lower().startswith(".git")
        and re.fullmatch(r"[a-zA-Z0-9_.+-]+", part)
        for part in path.split("/")
    )


def snapshot(task: dict, *, offline: bool) -> dict[str, bytes]:
    repo, sha = task["repo"], task["sha"]
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo) or not re.fullmatch(
        r"[0-9a-f]{40}", sha
    ):
        raise ValueError("invalid scope")
    case = task["case"]
    if not re.fullmatch(r"[\w.-]+-\d+", case) or not safe(case) or not safe(repo):
        raise ValueError("invalid case")
    url = f"https://codeload.github.com/{repo}/zip/{sha}"
    archive = fetch(case + ".zip", url, 32 << 20, offline=offline)
    prefix = repo.split("/")[1] + "-" + sha + "/"
    sources = {}
    with ZipFile(io.BytesIO(archive)) as zf:
        if zf.comment != sha.encode() or len(zf.infolist()) > 30_000:
            raise ValueError("unexpected archive")
        size = 0
        for entry in zf.infolist():
            if not entry.filename.startswith(prefix):
                raise ValueError("wrong archive root")
            name = entry.filename[len(prefix) :]
            if (
                entry.is_dir()
                or stat.S_ISLNK(entry.external_attr >> 16)
                or not safe(name)
                or entry.file_size > 2 << 20
            ):
                continue
            size += entry.file_size
            if size > 128 << 20 or name in sources:
                raise ValueError("oversized or duplicate archive member")
            sources[name] = zf.read(entry)
    return sources


def paths(diff: str) -> list[str]:
    files = re.findall(r"^diff --git a/\S+ b/(\S+)$", diff, flags=re.MULTILINE)
    if not files or any(not safe(name) for name in files):
        raise ValueError("unsafe or unsupported reference patch")
    return files


def applies(sources: dict[str, bytes], diff: str) -> bool:
    """Static Git check against exact pre-fix bytes in an empty scratch directory."""
    with tempfile.TemporaryDirectory() as root:
        for name in paths(diff):
            if name in sources:
                target = Path(root, name)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(sources[name])
        result = subprocess.run(
            ["git", "apply", "--check", "--no-index", "-"],
            check=False,
            cwd=root,
            input=diff.encode(),
            timeout=10,
            env={
                "PATH": os.defpath,
                "HOME": root,
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_CEILING_DIRECTORIES": root,
            },
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return result.returncode == 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--freeze", action="store_true")
    args = parser.parse_args()
    frozen, _ = manifest(offline=args.offline, write=args.freeze)
    print(f"{len(frozen)} task records, manifest verified.")
