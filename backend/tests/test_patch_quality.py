"""Exercise the real patch builder and Git on a trusted synthetic input."""

import subprocess

from contribution_drafter import make_patch
from provider import Edit


def test_patch_applies_cleanly(tmp_path):
    source = "def hello():\n    print('Hello World')\n    return False\n"
    target = tmp_path / "target.py"
    target.write_text(source)
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    subprocess.run(
        ["git", "add", "target.py"], cwd=tmp_path, check=True, capture_output=True
    )
    edit = Edit(
        path=target.name,
        before="    print('Hello World')\n    return False",
        after="    print('Hello Groundwork')\n    return True",
    )
    patch, expected = make_patch(
        {target.name: source}, [{"path": target.name, "quote": source}], edit
    )
    for flags in (["--check"], []):
        subprocess.run(
            ["git", "apply", *flags, "-"],
            input=patch,
            cwd=tmp_path,
            check=True,
            capture_output=True,
            text=True,
        )
    assert (
        target.read_text()
        == expected
        == source.replace("World", "Groundwork").replace("False", "True")
    )
