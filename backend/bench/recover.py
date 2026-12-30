"""Offline follow-up for reviewed Phase 2 patches. Never relax VM result checks."""

import argparse
import json
import zlib
from pathlib import Path
from unittest.mock import patch

from bench import corpus, phase2
from bench.corpus import digest
from runner import image, machine, prepare, replay

DOCS = corpus.ROOT / "docs" / "phase4"
LOCK = json.loads((DOCS / "verification-lock.json").read_text())
IDS = {"5014", "4966", "6461", "7432", "7490", "7571"}
EXPAND = {"7432", "7490"}


def expand(names):
    result = []
    for name in names:
        matches = [n for n in LOCK["expand"] if n.split(" ")[0] == name]
        result.extend(matches or [name])
    if len(result) != len(names) + 1 or not set(LOCK["expand"]).issubset(result):
        raise ValueError("unexpected parameter mapping")
    machine.validate_tests(result)
    return result


def dependencies(download=False):
    for name, checksum in LOCK["wheels"].items():
        path = image.CACHE / name
        if download and not path.exists():
            data = prepare.fetch("phase4", name, checksum)
            if digest(data) != checksum:
                raise ValueError("wheel mismatch")
            path.parent.mkdir(exist_ok=True)
            with path.open("xb") as f:
                f.write(data)
        if digest(path.read_bytes()) != checksum:
            raise ValueError(name)


def pinned():
    result = {}
    for name, checksum in LOCK["inputs"].items():
        raw = (phase2.DOCS / name).read_bytes()
        if digest(raw) != checksum:
            raise ValueError(name)
        result.update(json.loads(raw)["cases"])
    return result


def layers(number, base, core):
    wheels = LOCK["wheels"]
    if number == "5014":
        selected = {
            k: v
            for k, v in (image.LOCK["core"] | wheels).items()
            if k.startswith("phase4/setuptools-")
            or k.startswith("core/")
            and not k.startswith("core/setuptools-")
        }
        with patch.dict(image.LOCK, {"compatible": selected}):
            return [base, image.wheels("compatible"), image.wheels("web")]
    if number in {"4966", "6461"}:
        with patch.dict(
            image.LOCK,
            {
                "dask": {
                    k: v
                    for k, v in wheels.items()
                    if not k.startswith("phase4/setuptools-")
                }
            },
        ):
            return [base, core, image.wheels("numeric"), image.wheels("dask")]
    return [base, core]


def run():
    history = pinned()
    _, records = corpus.manifest(offline=True)
    kernel = image.checked("kernel", "vmlinuz")
    if (
        zlib.decompress(kernel[kernel.index(bytes.fromhex("1f8b08")) :], 31)
        != (image.CACHE / "Image").read_bytes()
    ):
        raise ValueError("kernel mismatch")
    base, core = image.base(), image.wheels("core")
    report = {
        "lock": digest(LOCK),
        "runner": digest(
            {
                p.name: digest(p.read_bytes())
                for p in image.ROOT.iterdir()
                if p.is_file()
            }
        ),
        "script": digest(Path(__file__).read_bytes()),
        "launcher": digest((image.CACHE / "guest").read_bytes()),
        "probes": machine.probes([base, core]),
        "cases": {},
    }
    for task in phase2.load_tasks():
        case = task["case"]
        n = case.split("-")[-1]
        if n not in IDS:
            continue
        original = history[case]
        row = records[case]
        tests = json.loads(row["FAIL_TO_PASS"]) + json.loads(row["PASS_TO_PASS"])
        source = corpus.snapshot(task, offline=True)
        if (
            digest(task) != original["task"]
            or phase2._tree_digest(source) != task["tree_sha256"]
        ):
            raise ValueError("unreviewed task")
        if n in EXPAND:
            tests = expand(tests)
        machine.validate_tests(tests)
        files = replay.apply(source, row["test_patch"])
        if case.startswith("pytest-dev"):
            files.setdefault(
                "src/_pytest/_version.py", f"version = '{row['version']}.0'\n".encode()
            )
        inputs = layers(n, base, core)
        fail = task["fail_to_pass"]
        result = {
            "task": digest(task),
            "tests": digest(tests),
            "expanded": n in EXPAND,
            "image": digest([digest(x) for x in inputs] + [image.LOCK["kernel"]]),
            "fail": fail,
            "pass": len(tests) - fail,
            "before": machine.boot(inputs, files, tests),
            "accepted": machine.boot(inputs, replay.apply(files, row["patch"]), tests),
            "candidates": {},
        }
        for key, candidate in original["candidates"].items():
            raw = (corpus.CACHE / "drafts" / (key + ".patch")).read_bytes()
            if digest(raw) != key:
                raise ValueError("draft mismatch")
            after = machine.boot(inputs, replay.apply(files, raw.decode()), tests)
            verdict = replay.classify(
                result["before"], result["accepted"], after, fail, len(tests) - fail
            )
            result["candidates"][key] = {
                "assignments": candidate["assignments"],
                "after": after,
                "outcome": verdict,
            }
            print(
                case,
                key[:8],
                verdict,
                [
                    (x["state"], x.get("flags"), x.get("vector", "").count("P"))
                    for x in (result["before"], result["accepted"], after)
                ],
                flush=True,
            )
        report["cases"][case] = result
        (image.CACHE / "phase4" / "recovery.json").write_text(
            json.dumps(report, indent=2) + "\n"
        )
    if len(report["cases"]) != len(IDS):
        raise ValueError("missing cases")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fetch-wheels", action="store_true")
    args = p.parse_args()
    dependencies(args.fetch_wheels)
    if not args.fetch_wheels:
        run()
