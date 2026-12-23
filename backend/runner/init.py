#!/usr/local/bin/python3.9 -IBS
"""Guest PID 1. Copied into the RAM disk, never imported by the host."""

import ctypes
import hashlib
import json
import os
import re
import resource
import selectors
import subprocess
import time

LIBC = ctypes.CDLL(None)
ENV = {
    "PATH": "/usr/local/bin:/usr/bin",
    "HOME": "/tmp",
    "TMPDIR": "/tmp",
    "LANG": "C.UTF-8",
    "USER": "nobody",
    "PYTHONDONTWRITEBYTECODE": "1",
    "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
    "OPENBLAS_NUM_THREADS": "1",
    "OMP_NUM_THREADS": "1",
    "HYPOTHESIS_STORAGE_DIRECTORY": "/tmp/hypothesis",
    "PYTHONPATH": "/workspace/src:/workspace:/deps",
}


def restrict():
    os.setsid()
    for kind, maximum in (
        (resource.RLIMIT_CPU, 30),
        (resource.RLIMIT_AS, 700 << 20),
        (resource.RLIMIT_FSIZE, 8 << 20),
        (resource.RLIMIT_CORE, 0),
        (resource.RLIMIT_NOFILE, 96),
        (resource.RLIMIT_NPROC, 32),
    ):
        resource.setrlimit(kind, (maximum, maximum))
    os.setgroups([])
    os.setgid(65534)
    os.setuid(65534)
    if LIBC.prctl(38, 1, 0, 0, 0) != 0:
        os._exit(126)


def run(plan):
    if LIBC.mount(b"proc", b"/proc", b"proc", 14, None) != 0:
        return {"state": "mount_failed"}
    read_fd, write_fd = os.pipe()
    proc = subprocess.Popen(
        ["/usr/local/bin/python3.9", "-IBS", "/worker.py", str(write_fd)],
        cwd="/workspace",
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        env=ENV,
        pass_fds=(write_fd,),
        preexec_fn=restrict,  # noqa: PLW1509 - single-threaded guest PID 1
    )
    os.close(write_fd)
    stdout = bytearray()
    report = bytearray()
    pending = memoryview(json.dumps(plan).encode())
    state = "complete"
    start = time.monotonic()
    with selectors.DefaultSelector() as events:
        events.register(proc.stdout, selectors.EVENT_READ, stdout)
        events.register(read_fd, selectors.EVENT_READ, report)
        events.register(proc.stdin, selectors.EVENT_WRITE)
        while events.get_map() or proc.poll() is None:
            if time.monotonic() - start > (1 if plan.get("probe") == "timeout" else 34):
                state = "timeout"
                break
            if len(stdout) > 1 << 20 or len(report) > 16384:
                state = "output_limit"
                break
            for key, mask in events.select(0.05):
                if mask == selectors.EVENT_WRITE:
                    try:
                        pending = pending[os.write(key.fd, pending[:4096]) :]
                    except BrokenPipeError:
                        pending = b""
                    if not pending:
                        events.unregister(key.fd)
                        proc.stdin.close()
                else:
                    chunk = os.read(key.fd, 8192)
                    if not chunk:
                        events.unregister(key.fd)
                    key.data.extend(chunk)
    if proc.poll() is None:
        proc.kill()
    code = proc.wait()
    valid = re.fullmatch(rb"[PFUSX]+", report) and len(report) == len(plan["tests"])
    if state == "complete" and (
        not valid or code not in (0, 1) or (code == 0) != (b"F" not in report)
    ):
        state = "invalid_result"
    flags = {
        "missing_dependency": b"ModuleNotFoundError",
        "import": b"ImportError",
        "permissions": b"PermissionError",
        "collection": b"ERROR collecting",
        "fixture": b"fixture ",
        "config": b"usage:",
        "attribute": b"AttributeError",
        "syntax": b"SyntaxError",
        "network": b"ConnectionError",
    }
    missing = re.findall(rb"No module named '([a-zA-Z_0-9.]{1,60})'", stdout)
    return {
        "state": state,
        "exit": code,
        "output_bytes": len(stdout),
        "output_sha256": hashlib.sha256(stdout).hexdigest(),
        "flags": sorted(k for k, v in flags.items() if v in stdout),
        "missing_sha256": sorted({hashlib.sha256(v).hexdigest() for v in missing})[:5],
        "vector": report.decode("ascii") if valid else "",
    }


if __name__ == "__main__":
    try:
        with open("/plan.json") as handle:
            result = run(json.load(handle))
    except (OSError, ValueError, subprocess.SubprocessError):
        result = {"state": "init_failed"}
    print("GW1 " + json.dumps(result, separators=(",", ":")), flush=True)
    time.sleep(0.075)
    LIBC.reboot(0x4321FEDC)
