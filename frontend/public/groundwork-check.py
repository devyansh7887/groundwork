"""Record the exit status of a test command in a trusted local Git checkout.

Run with Python 3.10+ and -I from your checkout root. This is not a sandbox.
Only run commands you have reviewed. The JSON contains command arguments and
changed tracked paths, test identifiers, so keep secrets out of arguments. No test logs are saved.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path


def git(*args: str) -> bytes:
    # No implicit network fetch in a partial clone. Read actual commits.
    env = dict(
        os.environ,
        GIT_NO_LAZY_FETCH="1",
        GIT_ALLOW_PROTOCOL="",
        GIT_NO_REPLACE_OBJECTS="1",
        GIT_TERMINAL_PROMPT="0",
    )
    return subprocess.check_output(
        ["git", "--no-pager", *args], env=env, stderr=subprocess.DEVNULL
    )


def matches_remote(repo: str) -> bool:
    for name in ("upstream", "origin"):
        try:
            url = git("remote", "get-url", name).decode().strip().lower()
        except subprocess.CalledProcessError:
            continue
        if re.fullmatch(
            r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)"
            + re.escape(repo.lower())
            + r"(?:\.git)?/?",
            url,
        ):
            return True
    return False


def snapshot(base: str, after: bool) -> dict[str, object]:
    head = git("rev-parse", "HEAD").decode().strip()
    clean = not git(
        "status",
        "--porcelain",
        "-z",
        "--untracked-files=all",
        "--ignore-submodules=none",
    )
    branch = git("branch", "--show-current").decode().strip()
    diff = (
        "diff",
        "--no-ext-diff",
        "--no-textconv",
        "--no-renames",
        "--ignore-submodules=none",
    )
    paths = git(*diff, "--name-only", "-z", base, "--").decode().split("\0")[:-1]
    if after and (not branch or not clean or head == base or not paths):
        raise ValueError(
            "After needs a named branch with committed changes and a clean working tree."
        )
    if len(paths) > 500 or any(not p.isprintable() for p in paths):
        raise ValueError("Too many changes or an unsupported filename.")
    digest = hashlib.sha256(git(*diff, "--binary", base, "--")).hexdigest()
    return {
        "head": head,
        "branch": branch,
        "clean": clean,
        "changed": paths,
        "files": edits(paths),
        "diffSha256": digest,
    }


def edits(paths: list[str]) -> list[dict[str, str]]:
    files = []
    for path in paths:
        file = Path(path)
        if (
            file.is_symlink()
            or not file.is_file()
            or not file.resolve().is_relative_to(Path.cwd())
        ):
            continue
        hasher = hashlib.sha256()
        with file.open("rb") as stream:
            for chunk in iter(lambda: stream.read(65536), b""):
                hasher.update(chunk)
        files.append({"path": path, "sha256": hasher.hexdigest()})
    return files


def junit_cases(path: Path) -> dict[str, str]:
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 8 << 20:
        raise ValueError(
            "Expected a fresh JUnit XML file under 8 MiB. Narrow the run and check the runner's output flag."
        )
    text = path.read_text(encoding="utf-8")
    if "<!" in text.replace("<![CDATA[", "") or "\0" in text:
        raise ValueError(
            "Use plain UTF-8 JUnit XML without declarations or custom entities."
        )
    cases = {}
    for item in ET.fromstring(text).iter("testcase"):
        name = item.get("name", "").strip()
        key = item.get("classname", "") + "::" + name
        if not name or key in cases:
            raise ValueError("JUnit needs distinct test names. Select a smaller suite.")
        outcomes = {child.tag for child in item}
        if "error" in outcomes or outcomes & {
            "rerunFailure",
            "flakyFailure",
            "flakyError",
            "rerunError",
        }:
            raise ValueError(
                "Test setup, collection or retries failed. Inspect the first error and rerun without retries."
            )
        cases[key] = (
            "skipped"
            if "skipped" in outcomes
            else "failed"
            if "failure" in outcomes
            else "passed"
        )
    return cases


def unittest_cases(stderr: str) -> dict[str, str]:
    cases = {}
    for method, owner, result in re.findall(
        r"^(\S+) \(([^\n]+?)\) \.\.\. (ok|FAIL|skipped)\b", stderr, re.MULTILINE
    ):
        name = owner if owner.endswith("." + method) else owner + "." + method
        if name in cases:
            raise ValueError("Duplicate unittest case. Run just the regression module.")
        cases[name] = {"ok": "passed", "FAIL": "failed", "skipped": "skipped"}[result]
    total = re.search(r"^Ran (\d+) tests? in ", stderr, re.MULTILINE)
    if not total or int(total.group(1)) != len(cases):
        raise ValueError(
            "Could not match every unittest result. Check setup errors or run a focused test without subtests or docstrings."
        )
    return cases


def run_check(
    command: list[str], junit: Path | None, test: str | None
) -> tuple[int, dict[str, object]]:
    exe = Path(command[0]).name.lower()
    args = command[1:]
    python = re.fullmatch(r"python(?:3(?:\.\d+)?)?(?:\.exe)?", exe)
    while python and args and args[0] in {"-B", "-I", "-u"}:
        args = args[1:]
    pytest = (
        exe in {"pytest", "pytest.exe", "py.test"}
        or python
        and args[:2] == ["-m", "pytest"]
    )
    unittest = python and args[:2] == ["-m", "unittest"]
    script = python and args and args[0].endswith(".py") and not args[0].startswith("-")
    if junit and (
        junit.resolve().is_relative_to(Path.cwd())
        or junit.suffix != ".xml"
        or junit.exists()
        or junit.is_symlink()
    ):
        raise ValueError(
            "Choose a new .xml file outside the checkout and configure your runner to write it."
        )
    with tempfile.TemporaryDirectory() as temp:
        if pytest and not junit:
            if any(arg.startswith(("--junitxml", "--junit-xml")) for arg in command):
                raise ValueError(
                    "Remove the XML output option. Groundwork requests pytest XML automatically."
                )
            junit = Path(temp) / "results.xml"
            command = command + ["--junitxml=" + str(junit)]
        if unittest and not junit:
            with tempfile.TemporaryFile() as log:
                code = subprocess.run(
                    [*command, "-v"], stderr=log, check=False
                ).returncode
                if log.tell() > 8 << 20:
                    raise ValueError("Choose fewer unittest cases and retry.")
                log.seek(0)
                stderr = log.read().decode(errors="replace")
                sys.stderr.write(stderr)
            mode = "unittest"
            cases = unittest_cases(stderr)
        else:
            code = subprocess.run(command, check=False, shell=False).returncode
            if junit:
                mode = "junit"
                cases = junit_cases(junit)
            else:
                mode = "script" if script else "command"
                test = args[0] if script else test
                cases = {}
    if cases or mode in {"junit", "unittest"}:
        if not cases or all(item == "skipped" for item in cases.values()):
            raise ValueError(
                "No tests ran. Check your test selector and skipped dependencies."
            )
        if (code != 0) != ("failed" in cases.values()):
            raise ValueError(
                "Test failures disagree with the exit code. Check setup errors or fail-fast settings."
            )
        test = None
    return code, {
        "mode": mode,
        "testFile": str(Path(test)) if test else None,
        "cases": [{"id": key, "result": cases[key]} for key in sorted(cases)],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--repo", required=True, metavar="OWNER/NAME")
    parser.add_argument("--issue", required=True, type=int)
    parser.add_argument("--base", required=True, metavar="FULL_SHA")
    parser.add_argument("--phase", required=True, choices=["before", "after"])
    parser.add_argument(
        "--out", required=True, type=Path, help="New JSON path outside checkout"
    )
    runner = parser.add_mutually_exclusive_group()
    runner.add_argument(
        "--junit",
        type=Path,
        help="Fresh JUnit XML output from your command, outside checkout. Pytest is automatic.",
    )
    runner.add_argument(
        "--test-file",
        help="For runners without JUnit, name the staged regression file. Only its bytes and command outcome are checked.",
    )
    args, separator, command = partition(sys.argv[1:])
    a = parser.parse_args(args)
    if (
        not separator
        or not command
        or not command[0].strip()
        or any(arg and not arg.isprintable() for arg in command)
    ):
        parser.error("Supply your reviewed test command after --")
    if not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/(?!\.+$)[A-Za-z0-9_.-]{1,100}", a.repo
    ):
        parser.error("Invalid repository. Use owner/name.")
    if not 0 < a.issue < 10**10 or not re.fullmatch("[0-9a-f]{40}", a.base):
        parser.error("Use a positive issue number and a full lowercase commit SHA.")
    if (
        Path(git("rev-parse", "--show-toplevel").decode().strip()).resolve()
        != Path.cwd()
    ):
        parser.error("Run from the root of your checkout.")
    out = a.out.parent.resolve(strict=True) / a.out.name
    if (
        out.is_relative_to(Path.cwd())
        or out.suffix != ".json"
        or out.exists()
        or out.is_symlink()
    ):
        parser.error("Use a new .json file outside your checkout.")
    if not matches_remote(a.repo):
        parser.error(
            "Neither upstream nor origin matches the requested GitHub repository."
        )
    try:
        git("merge-base", "--is-ancestor", a.base, "HEAD")
    except subprocess.CalledProcessError:
        parser.error("The selected base must be present and an ancestor of HEAD.")
    state = snapshot(a.base, a.phase == "after")
    record = dict(
        version=1,
        repo=a.repo,
        issue=a.issue,
        base=a.base,
        phase=a.phase,
        command=command,
        **state,
    )
    if len(json.dumps(record)) > 60000:
        parser.error("The report would exceed 60 KB. Narrow your change or command.")
    code, evidence = run_check(command, a.junit, a.test_file)
    if code < 0:
        parser.error("Command interrupted. No report written.")
    if snapshot(a.base, a.phase == "after") != state:
        parser.error("The tested checkout changed during the run. Review and retry.")
    if not state["files"] or (
        a.phase == "before" and len(state["files"]) != len(state["changed"])
    ):
        parser.error(
            "Stage a new or modified regular regression file with git add before testing."
        )
    if not evidence["cases"] and evidence["testFile"] not in {
        entry["path"] for entry in state["files"]
    }:
        parser.error(
            "Stage the regression script with git add. For other runners add --test-file path/to/test before -- or supply --junit."
        )
    record.update(evidence=evidence, exitCode=code)
    if len(json.dumps(record)) > 65536:
        parser.error("Report exceeds 64 KiB. Select fewer test cases.")
    with os.fdopen(os.open(out, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        json.dump(record, f)
    print(f"Command exited {code}. Local report saved to {out}.")
    return code


def partition(argv: list[str]) -> tuple[list[str], bool, list[str]]:
    if "--" not in argv:
        return argv, False, []
    index = argv.index("--")
    return argv[:index], True, argv[index + 1 :]


if __name__ == "__main__":
    try:
        sys.exit(main())
    except FileNotFoundError as exc:
        sys.exit(
            f"Could not find {exc.filename}. Check the output folder, install the required tools and activate the project environment."
        )
    except (OSError, ValueError, ET.ParseError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Could not record this run. {exc}")
