"""Groundwork frozen retrieval replay. Only Git plumbing reads target trees."""

import argparse
import json
import math
import platform
import re
import resource
import subprocess
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path
from time import perf_counter, process_time

from bench import corpus, phase2
from bench.freeze4 import COUNTS, ROOT, select
from retrieval import build_index, rank

CACHE = corpus.ROOT / ".local/p4"
ARMS = ("hybrid", "lexical", "bm25", "tfidf", "full_bm25")


def acquire(tasks):
    for repo in COUNTS:
        path = CACHE / repo.split("/")[0]
        subprocess.run(["git", "init", "-q", "--bare", path], check=True)
        refs = [
            t["sha"] + ":refs/cases/" + t["case"] for t in tasks if t["repo"] == repo
        ]
        subprocess.run(
            [
                "git",
                "-C",
                path,
                "fetch",
                "--no-tags",
                "--depth=1",
                "--no-write-fetch-head",
                "https://github.com/" + repo + ".git",
                *refs,
            ],
            check=True,
        )


def source(task):
    git = ["git", "-C", CACHE / task["repo"].split("/")[0]]
    tree = subprocess.check_output([*git, "ls-tree", "-rlz", task["sha"]])
    names = {}
    for item in tree.split(b"\0")[:-1]:
        flags, name = item.split(b"\t", 1)
        mode, kind, oid, size = flags.split()
        path = name.decode("utf8", "replace")
        if (
            mode in (b"100644", b"100755")
            and kind == b"blob"
            and path.endswith(".py")
            and corpus.safe(path)
            and int(size) <= 2 << 20
        ):
            names[path] = oid
    output = subprocess.check_output(
        [*git, "cat-file", "--batch"],
        input=b"".join(oid + b"\n" for oid in names.values()),
    )
    files = {}
    pos = 0
    for path, expected in names.items():
        stop = output.index(b"\n", pos)
        oid, kind, size = output[pos:stop].split()
        if oid != expected or kind != b"blob":
            raise ValueError("Invalid Git object")
        files[path] = output[stop + 1 : stop + 1 + int(size)]
        pos = stop + 2 + int(size)
    if not files or pos != len(output):
        raise ValueError("Incomplete tree")
    return files


@lru_cache(maxsize=4500)
def counts(path, text):
    return Counter(re.findall("[a-z0-9]+", path.lower() + " " + text.lower()))


def sparse(files, query, cosine=False):
    q = counts("", query)
    docs = {p: counts(p, t) for p, t in files.items()}
    n = len(docs)
    freq = Counter(term for doc in docs.values() for term in doc)
    avg = sum(d.total() for d in docs.values()) / n or 1
    scores = {}
    if cosine:
        idf = {t: 1 + math.log((n + 1) / (df + 1)) for t, df in freq.items()}

        def vector(d):
            return {t: (1 + math.log(c)) * idf[t] for t, c in d.items() if t in idf}

        def norm(v):
            return math.sqrt(sum(w * w for w in v.values())) or 1

        v = vector(q)
        length = norm(v)
        for path, d in docs.items():
            w = vector(d)
            scores[path] = sum(x * w.get(t, 0) for t, x in v.items()) / (
                length * norm(w)
            )
    else:
        weights = {t: math.log(1 + (n - freq[t] + 0.5) / (freq[t] + 0.5)) for t in q}
        for path, d in docs.items():
            bias = 1.2 * (0.25 + 0.75 * d.total() / avg)
            scores[path] = sum(
                w * 2.2 * d[t] / (d[t] + bias) for t, w in weights.items() if t in d
            )
    return sorted(scores, key=lambda p: (-scores[p], p))[:8]


def predict(raw, query):
    times = {}
    predictions = {}
    start = perf_counter()
    files = phase2.sample(raw, query, improved=True)
    sampling = perf_counter() - start
    start = perf_counter()
    index = build_index(files)
    indexing = perf_counter() - start
    for method in ARMS:
        start = perf_counter()
        if method in ("hybrid", "lexical"):
            predicted = [r["path"] for r in rank(index, files, query, method, limit=8)]
            charge = sampling + indexing
        elif method == "full_bm25":
            full = {}
            for path, body in raw.items():
                if b"\0" not in body:
                    try:
                        full[path] = body.decode()
                    except UnicodeDecodeError:
                        continue
            predicted = sparse(full, query)
            charge = 0
        else:
            predicted = sparse(files, query, method == "tfidf")
            charge = sampling
        predictions[method] = predicted
        times[method] = round(1000 * (perf_counter() - start + charge), 3)
    return {
        "predictions": predictions,
        "ms": times,
        "eligible": len(raw),
        "sample": sorted(files),
        "indexed": len(index["files"]),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    data = corpus.dataset(offline=not args.fetch)
    tasks = select(data)
    if tasks != json.loads((ROOT / "manifest.json").read_text()):
        raise ValueError("Selection differs from protocol")
    if args.fetch:
        acquire(tasks)
    args.destination.mkdir(parents=True, exist_ok=False)
    start = perf_counter()
    cpu = process_time()
    with (args.destination / "predictions.jsonl").open("x") as f:
        for i, t in enumerate(tasks):
            row = {"case": t["case"]}
            try:
                raw = source(t)
                row.update(predict(raw, data[t["case"]]["problem_statement"][:16000]))
            except (
                subprocess.CalledProcessError,
                OSError,
                ValueError,
                RuntimeError,
                LookupError,
                SyntaxError,
                MemoryError,
            ) as exc:
                row["error"] = type(exc).__name__
                print(t["case"], str(exc)[:200], flush=True)
            print(json.dumps(row, sort_keys=True), file=f, flush=True)
            if i % 10 == 9:
                print(i + 1, round(perf_counter() - start, 1), flush=True)
    usage = {
        "seconds": perf_counter() - start,
        "cpu_s": process_time() - cpu,
        "peak_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        / (1024**2 if sys.platform == "darwin" else 1024),
        "machine": platform.machine(),
        "os": platform.system(),
        "python": platform.python_version(),
        "cache": str(counts.cache_info()),
    }
    (args.destination / "usage.json").write_text(json.dumps(usage, indent=2) + "\n")


if __name__ == "__main__":
    main()
