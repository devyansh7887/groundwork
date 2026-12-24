"""Fail closed on a hung, noisy, incomplete or malformed guest."""

import json
import os
import re
import selectors
import signal
import subprocess
import tempfile
import time
from pathlib import Path

from bench.corpus import digest, safe
from runner.image import CACHE, payload


def read_limited(proc, timeout):
    buffer = bytearray()
    deadline = time.monotonic() + timeout
    with selectors.DefaultSelector() as events:
        events.register(proc.stdout, selectors.EVENT_READ)
        while time.monotonic() < deadline:
            if events.select(0.1):
                chunk = os.read(proc.stdout.fileno(), 8192)
                if not chunk:
                    break
                buffer.extend(chunk)
                if len(buffer) > 32768:
                    return {"state": "console_limit"}
        else:
            return {"state": "host_timeout"}
    proc.wait(timeout=2)
    lines = [s for s in buffer.splitlines() if s.startswith(b"GW1 ")]
    if proc.returncode != 0 or len(lines) != 1:
        return {"state": "guest_failed"}
    return json.loads(lines[0][4:])


def validate_tests(tests: list[str]) -> None:
    if (
        not 0 < len(tests) < 16384
        or len(set(tests)) != len(tests)
        or any(not safe(t.split("::")[0]) or t.startswith("-") for t in tests)
    ):
        raise ValueError("invalid or duplicate test IDs")


def boot(layers, sources, tests, *, probe=None, timeout=40):
    validate_tests(tests)
    plan = {"tests": tests}
    if probe:
        plan["probe"] = probe
    start = time.monotonic()
    with tempfile.TemporaryDirectory(dir=CACHE) as folder:
        ram = Path(folder, "init.cpio")
        extra = payload(sources, plan)
        with ram.open("xb") as f:
            for layer in layers:
                f.write(layer)
            f.write(extra)
        with subprocess.Popen(
            [CACHE / "guest", CACHE / "Image", ram],
            cwd=folder,
            env={"PATH": os.defpath, "HOME": folder},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        ) as vm:
            try:
                result = read_limited(vm, timeout)
            except (subprocess.TimeoutExpired, ValueError, RecursionError):
                result = {"state": "invalid_serial"}
            finally:
                if vm.poll() is None:
                    os.killpg(vm.pid, signal.SIGKILL)
                    vm.wait()
    if result["state"] == "complete":
        v = result["vector"]
        if (
            len(v) != len(tests)
            or not re.fullmatch("[PF]+", v)
            or result["exit"] != int("F" in v)
        ):
            result["state"] = "incomplete_tests"
    return dict(
        result, seconds=round(time.monotonic() - start, 4), input_sha256=digest(extra)
    )


def probes(layers):
    results = {}
    for mode, expected in [
        ("limits", "complete"),
        ("timeout", "timeout"),
        ("output", "output_limit"),
        ("spoof", "invalid_result"),
        ("limits_again", "complete"),
    ]:
        r = boot(layers, {"sample.py": b""}, ["sample.py"], probe=mode)
        if r["state"] != expected or (expected == "complete" and r["vector"] != "P"):
            raise RuntimeError(f"isolation probe {mode} failed: {r}")
        results[mode] = r
    return results
