"""Short, isolated HTTP test of immutable snapshot reads. Run as python -m bench.load."""

import asyncio
import json
import math
import os
import socket
import sys
import tempfile
from collections import Counter
from pathlib import Path
from time import perf_counter

import httpx

import cache_manager as cache


def seed(database: Path) -> list[tuple[str, str]]:
    previous = cache.DB_PATH
    cache.DB_PATH = database
    try:
        snapshots = []
        for i in range(8):
            sha = f"{i + 1:040x}"
            meta = {"repo_url": f"https://example.invalid/test/{i}", "sha": sha}
            key = cache.save(
                {"view": meta, "context": dict(meta, revision=sha)}, hit=True
            )
            snapshots.append((key, sha))
        return snapshots
    finally:
        cache.DB_PATH = previous


async def measure(
    client: httpx.AsyncClient, snapshots: list[tuple[str, str]], concurrency: int
) -> dict:
    ids: set[str] = set()
    elapsed: list[float] = []
    statuses: Counter[str] = Counter()
    failures: Counter[str] = Counter()

    async def worker(start: int) -> None:
        for n in range(start, 160, concurrency):
            key, sha = snapshots[n % len(snapshots)]
            then = perf_counter()
            try:
                r = await client.get(f"/api/analysis/{key}")
            except httpx.HTTPError as exc:
                failures[type(exc).__name__] += 1
                continue
            elapsed.append((perf_counter() - then) * 1000)
            statuses[str(r.status_code)] += 1
            rid = r.headers.get("x-request-id")
            if r.status_code != 200:
                failures["http"] += 1
            elif not rid or rid in ids:
                failures["request_id"] += 1
            else:
                ids.add(rid)
                try:
                    row = r.json()
                    if row["analysis_id"] != key or row["sha"] != sha:
                        failures["snapshot"] += 1
                except (KeyError, ValueError, TypeError):
                    failures["invalid_body"] += 1

    await asyncio.gather(*(worker(i) for i in range(concurrency)))
    elapsed.sort()

    def percentile(p: float) -> float | None:
        return round(elapsed[math.ceil(p * len(elapsed)) - 1], 3) if elapsed else None

    return {
        "clients": concurrency,
        "statuses": statuses,
        "failures": failures,
        "p50_ms": percentile(0.5),
        "p95_ms": percentile(0.95),
    }


async def run() -> None:
    with tempfile.TemporaryDirectory() as folder, socket.socket() as sock:
        database = Path(folder) / "test.sqlite"
        snapshots = seed(database)
        sock.bind(("127.0.0.1", 0))
        base = f"http://127.0.0.1:{sock.getsockname()[1]}"
        fd = sock.fileno()
        server = await asyncio.create_subprocess_exec(
            *[
                sys.executable,
                "-B",
                "-m",
                "uvicorn",
                "main:app",
                "--fd",
                str(fd),
                "--no-access-log",
                "--limit-concurrency",
                "20",
                "--log-level",
                "warning",
            ],
            pass_fds=(fd,),
            cwd=Path(__file__).resolve().parents[1],
            env={
                "PATH": os.environ["PATH"],
                "GROUNDWORK_DB": str(database),
                "GROUNDWORK_PROVIDER": "off",
            },
        )
        try:
            async with httpx.AsyncClient(
                base_url=base, trust_env=False, timeout=5
            ) as client:
                async with asyncio.timeout(10):
                    while server.returncode is None:
                        try:
                            (await client.get("/api/ready")).raise_for_status()
                            break
                        except httpx.ConnectError:
                            await asyncio.sleep(0.05)
                    else:
                        raise RuntimeError("API exited before readiness")
                results = [await measure(client, snapshots, n) for n in (1, 8)]
                print(json.dumps(results))
                if any(row["failures"] for row in results):
                    raise SystemExit(1)
        finally:
            if server.returncode is None:
                server.terminate()
                try:
                    await asyncio.wait_for(server.wait(), timeout=5)
                except TimeoutError:
                    server.kill()
                    await server.wait()


if __name__ == "__main__":
    asyncio.run(run())
