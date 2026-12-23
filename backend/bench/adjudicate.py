"""Verify independently signed checks. There is intentionally no host execution path."""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

from bench.corpus import CHECKER, digest

HASH = re.compile("[0-9a-f]{64}")


def require(value: bool, reason: str) -> None:
    if not value:
        raise ValueError(reason)


def verify_signature(payload: dict, signature: str, public_key: str) -> None:
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    require(
        isinstance(public_key, str)
        and HASH.fullmatch(public_key) is not None
        and isinstance(signature, str)
        and re.fullmatch("[a-f0-9]{128}", signature) is not None,
        "invalid signature encoding",
    )
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_key)).verify(
            bytes.fromhex(signature), bytes.fromhex(digest(payload))
        )
    except InvalidSignature as exc:
        raise ValueError("invalid runner signature") from exc


def tests(stage: dict, possible: set[str]) -> set[str]:
    """A callback returning only a success flag cannot establish a pass."""
    require(
        isinstance(stage, dict)
        and stage.keys() == possible
        and all(s in ("passed", "failed") for s in stage.values()),
        "unexpected, missing or skipped test",
    )
    return {test for test, status in stage.items() if status == "failed"}


def evaluate(payload: dict, record: dict) -> dict:
    require(
        isinstance(payload, dict)
        and {"applied", "before", "accepted", "after", "seconds"} <= payload.keys(),
        "incomplete signed result",
    )
    failing, passing = [
        {digest(name.encode()) for name in json.loads(record[key])}
        for key in ("FAIL_TO_PASS", "PASS_TO_PASS")
    ]
    require(
        bool(failing and passing) and not failing & passing, "ambiguous test groups"
    )
    expected = failing | passing
    before = tests(payload["before"], expected)
    accepted = tests(payload["accepted"], expected)
    require(
        before == failing and not accepted,
        "preflight did not reproduce or reference did not fix",
    )
    applied = payload["applied"]
    duration = payload["seconds"]
    require(
        type(applied) is bool
        and type(duration) in (float, int)
        and 0 < duration <= 120
        and math.isfinite(duration),
        "invalid check record",
    )
    if not applied:
        require(payload["after"] is None, "impossible test result")
        return {
            "status": "wrong",
            "reproduced": True,
            "applies": False,
            "fixed": None,
            "suite_clean": None,
            "runner_s": duration,
        }
    failed = tests(payload["after"], expected)
    return {
        "status": "wrong" if failed else "solved",
        "reproduced": True,
        "applies": True,
        "fixed": not bool(failed & failing),
        "suite_clean": not bool(failed & passing),
        "runner_s": duration,
    }


def adjudicate(
    row: dict, task: dict, record: dict, index: int, policy: dict, evidence: Path
) -> dict:
    """Policy comes from the operator independently of all solver and result files."""
    key = row["attempts"][index]["patch"]
    if key is None:
        return {"status": "no_patch", "applies": False}
    require(bool(HASH.fullmatch(key)), "invalid patch hash")
    require(
        isinstance(policy, dict)
        and isinstance(policy.get("images"), dict)
        and all(
            isinstance(policy.get(k), str) for k in ("public_key", "runner", "config")
        ),
        "malformed policy",
    )
    image = policy["images"].get(task["case"])
    require(
        isinstance(image, str)
        and bool(re.fullmatch("sha256:[0-9a-f]{64}", image))
        and HASH.fullmatch(policy["runner"]) is not None
        and policy["config"] == row["config"],
        "unapproved configuration",
    )
    binding = {
        **{k: row[k] for k in ("config", "case", "sha", "arm", "repeat", "sample")},
        "task": digest(task),
        "attempt": index,
        "patch": key,
        "version": CHECKER,
        "runner": policy["runner"],
        "image": image,
    }
    path = evidence / (digest(binding) + ".json")
    if not path.exists():
        return {"status": "pending"}
    require(
        path.is_file() and not path.is_symlink() and path.stat().st_size <= 8 << 20,
        "invalid runner file",
    )
    artifact = json.loads(path.read_text())
    require(
        isinstance(artifact, dict)
        and artifact.keys() == {"signature", "payload"}
        and isinstance(artifact["payload"], dict)
        and "binding" in artifact["payload"],
        "bad runner envelope",
    )
    payload = artifact["payload"]
    verify_signature(payload, artifact["signature"], policy["public_key"])
    require(digest(payload["binding"]) == digest(binding), "mismatched runner artifact")
    return evaluate(payload, record)
