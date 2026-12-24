"""Translate complete guest vectors to the existing independent test contract."""

import json

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from bench import adjudicate, corpus
from bench.corpus import digest


def issue(
    key: Ed25519PrivateKey, binding: dict, record: dict, stages: list[dict]
) -> dict:
    names = [
        name
        for group in ("FAIL_TO_PASS", "PASS_TO_PASS")
        for name in json.loads(record[group])
    ]
    if len(stages) != 3 or not all(s["state"] == "complete" for s in stages):
        raise ValueError("missing or incomplete guest stage")
    payload = {
        "binding": binding,
        "applied": True,
        "seconds": sum(s["seconds"] for s in stages),
    }
    for label, s in zip(("before", "accepted", "after"), stages, strict=True):
        if s["exit"] != int("F" in s["vector"]):
            raise ValueError("inconsistent exit")
        payload[label] = {
            digest(name.encode()): {"P": "passed", "F": "failed"}[code]
            for name, code in zip(names, s["vector"], strict=True)
        }
    adjudicate.evaluate(payload, record)
    return {
        "payload": payload,
        "signature": key.sign(bytes.fromhex(digest(payload))).hex(),
    }


def binding(row, task, index, runner, environment):
    return {
        **{k: row[k] for k in ("config", "case", "sha", "arm", "repeat", "sample")},
        "task": digest(task),
        "attempt": index,
        "patch": row["attempts"][index]["patch"],
        "version": corpus.CHECKER,
        "runner": runner,
        "image": environment,
    }
