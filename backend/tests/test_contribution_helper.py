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


def run(base: str, phase: str, *args: str, out: str = "", repo: str = "owner/project"):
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
