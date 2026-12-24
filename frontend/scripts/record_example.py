"""Re-record the manual Click walkthrough. Fetch data only from a pinned commit."""
from __future__ import annotations
import argparse
import difflib
import hashlib
import json
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

SHA = "2247b35ea1c47c727d7a06e51fa280e12a863ff6"
DIGESTS = {
    "_compat.py": "8db1da2965cf3e5dc66c6c53833cbc613ea1cd2440b9d0eb6aa8360eb46d4913",
    "utils.py": "4720e22c292047ff1a747546b1ba80e96d1d8e8158e2e21ff01cdddb6498db17",
    "types.py": "30a39185da37bbd98ef47153f7bfd310b04eac44bd9b9b2fe15998406337757e",
}
PATH = "src/click/_compat.py"
ROOT = Path(__file__).resolve().parents[1]


def read_file(name: str, local: Path | None) -> str:
    if local:
        raw = (local / name).read_bytes()
    else:
        url = f"https://raw.githubusercontent.com/pallets/click/{SHA}/src/click/{name}"
        with urlopen(url, timeout=15) as response:
            raw = response.read(200_000)
    if hashlib.sha256(raw).hexdigest() != DIGESTS[name]:
        raise ValueError(f"Source digest mismatch for {name}")
    return raw.decode("utf-8")


def time_apply(source: str, patch: str) -> int:
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp, PATH)
        target.parent.mkdir(parents=True)
        target.write_bytes(source.encode())
        start = time.monotonic()
        subprocess.run(["git", "apply", "--check", "-"], input=patch.encode(),
                       cwd=tmp, check=True, timeout=5)
        return round(1000 * (time.monotonic() - start))


def record(local: Path | None) -> None:
    source = {name: read_file(name, local) for name in DIGESTS}

    def window(name: str, start: int, end: int, symbol: str, detail: str) -> dict:
        quote = "\n".join(source[name].splitlines()[start - 1:end])
        return dict(path=f"src/click/{name}", start=start, end=end, quote=quote, symbol=symbol,
                    reason="Source excerpt", status="observed", detail=detail)

    files = [
        window("_compat.py", 466, 471, "_AtomicFile.close",
               "Line 470 calls os.replace without checking the delete flag."),
        window("_compat.py", 479, 485, "_AtomicFile.__exit__",
               "Line 485 passes delete=True when an exception leaves the context."),
        window("utils.py", 417, 427, "open_file",
               "The eager path passes atomic to open_stream at line 422."),
        window("types.py", 1004, 1008, "File.convert",
               "File.convert also forwards the atomic option to open_stream."),
    ]
    original = source["_compat.py"]
    old = "        os.replace(self._tmp_filename, self._real_filename)"
    new = "        if delete:\n            os.unlink(self._tmp_filename)\n        else:\n    " + old
    if original.count(old) != 1 or "delete" in "\n".join(files[0]["quote"].splitlines()[1:]):
        raise ValueError("Expected a unique target and an unused delete parameter")
    patch = "".join(difflib.unified_diff(
        original.splitlines(True), original.replace(old, new).splitlines(True),
        fromfile=f"a/{PATH}", tofile=f"b/{PATH}",
    ))
    ms = time_apply(original, patch)
    checks = [
        dict(name="Draft generated", status="pass", ms=None,
             reason="Built from a hand-authored replacement against the pinned file."),
        dict(name="Patch applies", status="pass", ms=ms,
             reason="git apply --check exited 0 against the original _compat.py."),
        dict(name="Bug reproduced", status="not_run", ms=None,
             reason="No execution of the upstream example."),
        dict(name="Regression fixed", status="not_run", ms=None,
             reason="No before-and-after test results."),
        dict(name="Suite clean", status="unavailable", ms=None,
             reason="This example has no isolated test runner."),
    ]
    data = dict(
        analysis_id="example", sha=SHA, repo_url="https://github.com/pallets/click",
        from_cache=False, warnings=[], arm="manual", provider=False, edges=[],
        issue=dict(title="Atomic writes overwrite files on error", number=3903,
                   body="A write fails inside a context manager. Click still replaces the original file with partial output."),
        files=files, checks=checks,
        summary="An exception may leave partial output in place of the original. The draft discards the temporary file on error.",
    )
    draft = dict(diff=patch, checks=checks, attempts=[dict(diff=patch, error=None, applies=True)],
                 draft_id="manual")
    output = ROOT / "src" / "example.json"
    output.write_text(json.dumps(dict(analysis=data, draft=draft), indent=2) + "\n")
    print(f"{SHA} • 3 matching digests • git apply --check passed in {ms}ms • {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", type=Path, help="Directory of exact Click source files")
    record(parser.parse_args().local)
