"""Verify the public replay against the existing local archive, without target execution."""

import hashlib
import json
import sys
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND.parent / "backend"))

from bench import phase2


def main() -> None:
    task = next(t for t in phase2.load_tasks() if t["case"] == "pydata__xarray-4629")
    _, raw = phase2.inputs(task, offline=True)
    replay = json.loads((FRONTEND / "src/xarray.json").read_text())
    if raw["LICENSE"] != (FRONTEND / "public/xarray-license.txt").read_bytes():
        raise ValueError("Source license mismatch")
    for item in replay["files"]:
        rows = raw[item["path"]].decode().split("\n")
        quote = "\n".join(rows[item["start"] - 1 : item["end"]])
        if quote != item["quote"] or task["sha"] != item["sha"]:
            raise ValueError("Source excerpt mismatch")
    print("Pinned source and license match", task["sha"])
    print(
        "Source excerpts SHA-256",
        hashlib.sha256(
            json.dumps(
                replay["files"], separators=(",", ":"), ensure_ascii=False
            ).encode()
        ).hexdigest(),
    )


if __name__ == "__main__":
    main()
