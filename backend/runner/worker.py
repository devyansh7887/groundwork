"""Unprivileged guest only. Never accept commands, pytest options or paths from the solver."""

import json
import os
import resource
import socket
import sys
import time
from pathlib import Path


def probe(mode):
    if mode == "timeout":
        time.sleep(15)
    if mode == "output":
        for _ in range(256):
            os.write(1, b"a" * 8192)
    if mode == "spoof":
        print('GW1 {"state":"complete","vector":"P"}')
        os._exit(0)
    assert os.getuid() == os.getgid() == 65534 and not os.getgroups()
    assert "NoNewPrivs:\t1" in Path("/proc/self/status").read_text()
    assert not set(os.listdir("/dev")) - {
        "console",
        "null",
        "zero",
        "random",
        "urandom",
        "shm",
    }
    assert not os.path.exists("/Users") and not os.path.exists("/var/run/docker.sock")
    assert not os.access("/dev/console", os.W_OK)
    assert not os.access("/plan.json", os.R_OK)
    assert not os.access("/workspace", os.W_OK)
    assert not os.access("/worker.py", os.W_OK)
    assert not os.access("/workspace/sample.py", os.W_OK)
    assert not os.access("/proc/1/fd/1", os.W_OK)
    assert all(name == "lo" for _, name in socket.if_nameindex())
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        assert sock.connect_ex(("192.0.2.1", 9)) != 0
    assert resource.getrlimit(resource.RLIMIT_CPU) == (30, 30)
    assert resource.getrlimit(resource.RLIMIT_NPROC) == (32, 32)
    assert resource.getrlimit(resource.RLIMIT_AS) == (700 << 20,) * 2
    assert resource.getrlimit(resource.RLIMIT_FSIZE) == (8 << 20,) * 2
    assert os.cpu_count() == 1
    assert int(Path("/proc/meminfo").read_text().splitlines()[0].split()[1]) <= 1024**2
    assert not any(
        "virtiofs" in line or "9p " in line
        for line in Path("/proc/mounts").read_text().splitlines()
    )
    return 0, "P"


class Reporter:
    def __init__(self, tests):
        self.phases = {test: {} for test in tests}

    def pytest_collection_modifyitems(self, config, items):
        removed = [item for item in items if item.nodeid not in self.phases]
        config.hook.pytest_deselected(items=removed)
        items[:] = [item for item in items if item.nodeid in self.phases]

    def pytest_runtest_logreport(self, report):
        stages = self.phases[report.nodeid]
        if report.when in stages or hasattr(report, "wasxfail"):
            stages["duplicate_or_xfail"] = True
        stages[report.when] = report.outcome

    def status(self, phases):
        if not phases:
            return "U"
        if "skipped" in phases.values():
            return "S"
        if (
            set(phases) != {"setup", "call", "teardown"}
            or phases["setup"] != "passed"
            or phases["teardown"] != "passed"
        ):
            return "X"
        return {"failed": "F", "passed": "P"}.get(phases["call"], "X")


def execute(plan):
    if "probe" in plan:
        return probe(plan["probe"])
    sys.path[:0] = ["/workspace/src", "/workspace", "/deps"]
    import pytest

    tests = plan["tests"]
    reporter = Reporter(tests)
    files = sorted({name.split("::")[0] for name in tests})
    opts = [
        "-q",
        "--disable-warnings",
        "--tb=short",
        "--color=no",
        "-p",
        "no:cacheprovider",
        "-o",
        "addopts=",
    ]
    if os.path.isfile("/workspace/src/_pytest/pytester.py"):
        opts.extend(["-p", "pytester"])
    code = pytest.main(opts + files, plugins=[reporter])
    return int(code), "".join(reporter.status(reporter.phases[test]) for test in tests)


if __name__ == "__main__":
    fd = int(sys.argv[1])
    os.set_inheritable(fd, False)
    exit_code, results = execute(json.load(sys.stdin))
    os.write(fd, results.encode("ascii"))
    os.close(fd)
    sys.exit(exit_code)
