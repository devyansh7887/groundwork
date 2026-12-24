"""Offline audit of the reviewed, digest-pinned patches only. Never an API route."""

import json
import os
import re
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path
from uuid import uuid4

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from bench import corpus, phase2
from bench.corpus import digest, safe
from runner import image, machine, receipt
from telemetry import stage

REVIEWED = "7f18ac2f8e6d9dcfd867a54df1db4f3a8db24f9d66458b9590d17561c5ad68ee"


def apply(files, patch):
    names = re.findall(r"^\+\+\+ b/(\S+)$", patch, re.MULTILINE)
    if not names or any(not safe(n) for n in names) or "120000" in patch:
        raise ValueError("unsupported patch")
    result = files.copy()
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        for name in names:
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if name in files:
                path.write_bytes(files[name])
        subprocess.run(
            ["git", "apply", "--no-index", "--whitespace=nowarn", "-"],
            input=patch.encode(),
            cwd=root,
            timeout=10,
            check=True,
            env={
                "PATH": os.defpath,
                "HOME": str(root),
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CEILING_DIRECTORIES": str(root.parent),
            },
        )
        for name in names:
            p = root / name
            if p.is_symlink() or not p.resolve().is_relative_to(root):
                raise ValueError("unsafe result")
            result[name] = p.read_bytes()
    return result


def classify(before, accepted, candidate, fail, passed):
    if (
        not fail
        or not passed
        or any(s["state"] != "complete" for s in (before, accepted, candidate))
    ):
        return "unavailable"
    if before["vector"] != "F" * fail + "P" * passed or accepted["vector"] != "P" * (
        fail + passed
    ):
        return "preflight_failed"
    vector = candidate["vector"]
    if len(vector) != fail + passed or set(vector) - set("PF"):
        return "unavailable"
    if "F" in vector[:fail]:
        return "regression_failed"
    return "preservation_failed" if "F" in vector else "verified"


def invalid_group(task, assignments):
    """Do not drop malformed evaluator entries or silently reduce the denominator."""
    unavailable = {"state": "invalid_test_ids"}
    return {
        "task": digest(task),
        "tree": task.get("tree_sha256"),
        "fail": task["fail_to_pass"],
        "pass": task["pass_to_pass"],
        "before": unavailable,
        "accepted": unavailable,
        "candidates": {
            key: {"assignments": arms, "after": unavailable, "outcome": "unavailable"}
            for key, arms in assignments.items()
        },
    }


def main():
    raw = (corpus.DOCS / "release-locked.jsonl").read_bytes()
    if digest(raw) != REVIEWED:
        raise ValueError("unreviewed run")
    assignments = {}
    rows = {}
    for row in map(json.loads, raw.splitlines()):
        rows[row["case"], row["arm"]] = row
        for i, a in enumerate(row["attempts"]):
            if a["patch"]:
                assignments.setdefault(row["case"], {}).setdefault(
                    a["patch"], []
                ).append([row["arm"], i])
    tasks, records = corpus.manifest(offline=True)
    fresh = (phase2.DOCS / "models/solver-7b-hybrid.jsonl").read_bytes()
    if (
        digest(fresh)
        != "6f592087bd244c51dd3a9125de1234c88ddd669a1b778e788d00d2ff4bcdd244"
    ):
        raise ValueError("unreviewed model run")
    for row in map(json.loads, fresh.splitlines()):
        rows[row["case"], "7b-hybrid"] = row
        for i, a in enumerate(row["attempts"]):
            if a["patch"]:
                assignments[row["case"]] = {a["patch"]: [["7b-hybrid", i]]}
    continuation = json.loads((image.ROOT / "continuation.json").read_bytes())
    for filename, checksum in continuation.items():
        encoded = (phase2.DOCS / "continuation/data" / filename).read_bytes()
        if digest(encoded) != checksum:
            raise ValueError("unreviewed continuation")
        for row in map(json.loads, encoded.splitlines()):
            label = row["model"] + "-hybrid"
            case = row["case"]
            rows[case, label] = row
            for index, attempt in enumerate(row["attempts"]):
                if key := attempt.get("patch"):
                    assignments.setdefault(case, {}).setdefault(key, []).append(
                        [label, index]
                    )
    tasks = phase2.load_tasks() + tasks
    kernel = image.checked("kernel", "vmlinuz")
    if (
        zlib.decompress(kernel[kernel.index(bytes.fromhex("1f8b08")) :], 31)
        != (image.CACHE / "Image").read_bytes()
    ):
        raise ValueError("kernel mismatch")
    layers = [image.base(), image.wheels("core")]
    trees = json.loads((image.ROOT / "historical-trees.json").read_bytes())
    keypair = Ed25519PrivateKey.generate()
    folder = image.CACHE / uuid4().hex
    folder.mkdir()
    print("Replay", folder.name, flush=True)
    runner = digest(
        {p.name: digest(p.read_bytes()) for p in image.ROOT.iterdir() if p.is_file()}
    )
    public = keypair.public_key().public_bytes_raw().hex()
    report = {
        "public_key": public,
        "runner": runner,
        "release": REVIEWED,
        "fresh": digest(fresh),
        "continuation": continuation,
        "lock": digest(image.LOCK),
        "launcher": digest((image.CACHE / "guest").read_bytes()),
        "probes": machine.probes(layers),
        "cases": {},
    }
    numeric = image.wheels("numeric")
    for task in sorted(tasks, key=lambda t: not t["case"].endswith("-6202")):
        case = task["case"]
        if case not in assignments or (len(sys.argv) > 1 and case not in sys.argv[1:]):
            continue
        r = records[case]
        tests = json.loads(r["FAIL_TO_PASS"]) + json.loads(r["PASS_TO_PASS"])
        if case.startswith("sympy"):
            (test_path,) = corpus.paths(r["test_patch"])
            tests = [test_path + "::" + name for name in tests]
        try:
            machine.validate_tests(tests)
        except ValueError:
            report["cases"][case] = invalid_group(task, assignments[case])
            (folder / "reviewed.json").write_text(json.dumps(report, indent=2) + "\n")
            print(case, "invalid_test_ids", flush=True)
            continue
        original = corpus.snapshot(task, offline=True)
        tree = phase2._tree_digest(original)
        if tree != task.get("tree_sha256", trees.get(case)):
            raise ValueError("tree mismatch")
        files = apply(original, r["test_patch"])
        if case.startswith("pytest-dev"):
            files.setdefault(
                "src/_pytest/_version.py", f"version = '{r['version']}.0'\n".encode()
            )
        inputs = layers + (
            [numeric] if case.startswith(("pydata", "sympy", "sphinx")) else []
        )

        if case.startswith("sphinx"):
            inputs.append(image.wheels("sphinx"))
        if "flask" in case:
            inputs.append(image.wheels("web"))

        environment = "sha256:" + digest(
            [digest(layer) for layer in inputs] + [image.LOCK["kernel"]]
        )

        def run(source, inputs=inputs, tests=tests, task=task):
            with stage("guest", target=task["sha"], task=task["case"]) as span:
                observed = machine.boot(inputs, source, tests)
                span.set_attributes(
                    {
                        "outcome": observed["state"],
                        "test_count": len(tests),
                        "failed": observed.get("vector", "").count("F"),
                    }
                )
                return observed

        result = {
            "task": digest(task),
            "tree": tree,
            "image": environment,
            "fail": task["fail_to_pass"],
            "pass": task["pass_to_pass"],
            "before": run(files),
            "accepted": run(apply(files, r["patch"])),
            "candidates": {},
        }
        for key, arms in assignments[case].items():
            patch = (corpus.CACHE / "drafts" / (key + ".patch")).read_bytes()
            if digest(patch) != key:
                raise ValueError("draft mismatch")
            after = run(apply(files, patch.decode()))
            outcome = classify(
                result["before"],
                result["accepted"],
                after,
                result["fail"],
                result["pass"],
            )
            result["candidates"][key] = {
                "assignments": arms,
                "after": after,
                "outcome": outcome,
            }
            with stage("checks.independent", task=case, target=task["sha"]) as span:
                span.set_attributes({"outcome": outcome, "patch_sha256": key})
            if outcome in {"verified", "regression_failed", "preservation_failed"}:
                for arm, index in arms:
                    row = rows[case, arm]
                    bound = receipt.binding(row, task, index, runner, environment)
                    if bound["patch"] != key or bound["sha"] != task["sha"]:
                        raise ValueError("assignment mismatch")
                    signed = receipt.issue(
                        keypair, bound, r, [result["before"], result["accepted"], after]
                    )
                    (folder / (digest(bound) + ".json")).write_text(
                        json.dumps(signed) + "\n"
                    )
            print(
                case,
                key[:8],
                outcome,
                [
                    (s["state"], s.get("flags"), s.get("vector", "").count("P"))
                    for s in (result["before"], result["accepted"], after)
                ],
                flush=True,
            )
        report["cases"][case] = result
        (folder / "reviewed.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
