"""Record the exit status of a test command in a trusted local Git checkout.

Run with Python 3.9+ and -I from your checkout root. This is not a sandbox.
Only run commands you have reviewed. The JSON contains command arguments and
changed tracked paths, so keep secrets out of arguments. No test logs are saved.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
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
        "diffSha256": digest,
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
    result = subprocess.run(command, check=False, shell=False)
    if result.returncode < 0:
        parser.error("Command interrupted. No report written.")
    if snapshot(a.base, a.phase == "after") != state:
        parser.error("The tested checkout changed during the run. Review and retry.")
    with os.fdopen(os.open(out, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        json.dump(dict(record, exitCode=result.returncode), f)
    print(f"Command exited {result.returncode}. Local report saved to {out}.")
    return result.returncode


def partition(argv: list[str]) -> tuple[list[str], bool, list[str]]:
    if "--" not in argv:
        return argv, False, []
    index = argv.index("--")
    return argv[:index], True, argv[index + 1 :]


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Could not record this run. {exc}")
