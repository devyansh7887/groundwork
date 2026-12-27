"""Exercise the downloadable local checker with a disposable, offline Git repo."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

CHECK = Path(__file__).resolve().parents[2] / "frontend/public/groundwork-check.py"


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], text=True).strip()


@pytest.fixture
def checkout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    root = tmp_path / "example"
    root.mkdir()
    monkeypatch.chdir(root)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    git("init", "-q", "-b", "fix-42")
    git("config", "user.email", "fixture@example.invalid")
    git("config", "user.name", "Fixture")
    git("remote", "add", "origin", "https://github.com/me/project.git")
    git("remote", "add", "upstream", "git@github.com:Owner/Project.git")
    Path("answer.py").write_text("value = 41\n")
    git("add", "answer.py")
    git("commit", "-qm", "Baseline")
    return git("rev-parse", "HEAD")


def run(
    base: str,
    phase: str,
    *args: str,
    out: str = "",
    repo: str = "owner/project",
    options: tuple[str, ...] = (),
):
    return subprocess.run(
        [
            sys.executable,
            "-I",
            str(CHECK),
            "--repo",
            repo,
            "--issue",
            "42",
            "--base",
            base,
            "--phase",
            phase,
            "--out",
            out or f"../{phase}.json",
            *options,
            "--",
            sys.executable,
            "-B",
            *args,
        ],
        capture_output=True,
        text=True,
        check=False,
    )


def test_regression_then_fix(checkout: str):
    Path("test.py").write_text(
        "import answer\nprint('local log')\nassert answer.value == 42\n"
    )
    git("add", "test.py")
    red = run(checkout, "before", "test.py", ";touch injected")
    assert red.returncode == 1 and "AssertionError" in red.stderr
    assert "local log" in red.stdout and not Path("injected").exists()
    before_text = Path("../before.json").read_text()
    assert "local log" not in before_text
    before = json.loads(before_text)
    assert before["exitCode"] == 1 and not before["clean"]
    assert before["changed"] == ["test.py"]
    assert before["head"] == before["base"] == checkout
    Path("answer.py").write_text("value = 42\n")
    git("commit", "-qam", "Fix answer and test")
    green = run(checkout, "after", "test.py", ";touch injected")
    assert green.returncode == 0, green.stderr
    after = json.loads(Path("../after.json").read_text())
    assert after["version"] == 1 and after["issue"] == 42
    assert after["repo"] == "owner/project"
    assert after["head"] == git("rev-parse", "HEAD")
    assert after["base"] == checkout
    assert after["phase"] == "after" and after["branch"] == "fix-42"
    assert after["clean"] and after["exitCode"] == 0
    assert after["command"] == before["command"]
    assert after["changed"] == ["answer.py", "test.py"]
    assert after["diffSha256"] != before["diffSha256"]


def test_rejects_invalid_evidence_before_run(checkout: str):
    sentinel = ("-c", "open('executed', 'w').close()")
    for bad in ("--help", "0" * 40, checkout[:8]):
        assert run(bad, "before", *sentinel).returncode
    assert run(checkout, "before", *sentinel, repo="owner/other").returncode
    assert run(checkout, "before", *sentinel, out="local.json").returncode
    assert run(checkout, "after", *sentinel).returncode
    Path("../before.json").write_text("original")
    assert run(checkout, "before", *sentinel).returncode
    assert Path("../before.json").read_text() == "original"
    git("commit", "-qm", "Empty change", "--allow-empty")
    assert run(checkout, "after", *sentinel).returncode
    Path("answer.py").write_text("value = 42\n")
    git("commit", "-qam", "Fix")
    Path("extra.txt").write_text("dirty")
    assert run(checkout, "after", *sentinel).returncode
    assert not Path("executed").exists()
    assert not Path("../after.json").exists()


def test_mutation_or_wrong_origin_cannot_pass(checkout: str):
    git(
        "remote", "set-url", "upstream", "https://github.com.evil.invalid/owner/project"
    )
    assert run(checkout, "before", "-c", "pass").returncode
    git("remote", "set-url", "origin", "https://github.com/owner/project")
    result = run(checkout, "before", "-c", "open('answer.py','w').close()")
    assert result.returncode and "changed during" in result.stderr
    assert not Path("../before.json").exists()


def test_detached_head_and_unrelated_base_are_rejected(checkout: str):
    git("switch", "-qc", "other")
    Path("answer.py").write_text("value = 99\n")
    git("commit", "-qam", "Other branch")
    other = git("rev-parse", "HEAD")
    git("switch", "-q", "fix-42")
    Path("answer.py").write_text("value = 42\n")
    git("commit", "-qam", "Fix")
    assert "ancestor" in run(other, "after", "-c", "pass").stderr
    git("switch", "--detach", "-q")
    assert "named branch" in run(checkout, "after", "-c", "pass").stderr
    assert not Path("../after.json").exists()


@pytest.mark.parametrize("runner", ["pytest", "unittest"])
def test_case_ids_counts_and_skips(checkout: str, runner: str):
    Path("test_answer.py").write_text(
        "import unittest, answer\n"
        "class Check(unittest.TestCase):\n"
        "    def test_value(self): self.assertEqual(answer.value, 42)\n"
        "    @unittest.skip('offline')\n"
        "    def test_other(self): pass\n"
    )
    git("add", "test_answer.py")
    red = run(checkout, "before", "-m", runner, "test_answer.py")
    assert red.returncode == 1, (red.stderr, red.stdout)
    before = json.loads(Path("../before.json").read_text())
    Path("answer.py").write_text("value = 42\n")
    git("commit", "-qam", "Repair")
    green = run(checkout, "after", "-m", runner, "test_answer.py")
    assert green.returncode == 0, green.stderr
    after = json.loads(Path("../after.json").read_text())
    assert before["files"][0] in after["files"]
    old = {v["id"]: v["result"] for v in before["evidence"]["cases"]}
    new = {v["id"]: v["result"] for v in after["evidence"]["cases"]}
    assert old.keys() == new.keys() and len(old) == 2
    assert set(old.values()) == {"failed", "skipped"}
    assert set(new.values()) == {"passed", "skipped"}


def test_empty_collection_blocked(checkout: str):
    Path("test_nothing.py").write_text("x = 1\n")
    git("add", "test_nothing.py")
    result = run(checkout, "before", "-m", "pytest", "test_nothing.py")
    assert "No tests ran" in result.stderr
    assert not Path("../before.json").exists()


def test_untracked_script_blocked(checkout: str):
    Path("test_untracked.py").write_text("assert False\n")
    result = run(checkout, "before", "test_untracked.py")
    assert "git add" in result.stderr
    assert not Path("../before.json").exists()


def test_command_only_does_not_claim_case_counts(checkout: str):
    Path("test.demo").write_text("expect 42")
    git("add", "test.demo")
    result = run(
        checkout, "before", "-c", "assert False", options=("--test-file", "test.demo")
    )
    assert result.returncode == 1
    before = json.loads(Path("../before.json").read_text())
    assert before["evidence"] == {
        "mode": "command",
        "testFile": "test.demo",
        "cases": [],
    }


def test_junit_requires_fresh_file_and_rejects_duplicates(checkout: str):
    Path("test.demo").write_text("expect 42")
    git("add", "test.demo")
    options = ("--junit", "../suite.xml")
    xml = '<testcase classname="suite" name="value"><failure/></testcase>'
    command = f"open('../suite.xml','w').write('<testsuite>{xml}{xml}</testsuite>');raise SystemExit(1)"
    invalid = run(checkout, "before", "-c", command, options=options)
    assert "distinct test names" in invalid.stderr
    stale = run(checkout, "before", "-c", "pass", options=options)
    assert "new .xml" in stale.stderr
    assert not Path("../before.json").exists()
