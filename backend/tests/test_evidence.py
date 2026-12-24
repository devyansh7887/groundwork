"""A name, a line range and a behavioural claim have different burdens of proof."""

import pytest

from evidence import check, check_all
from retrieval import build_index, rank

SHA = "1" * 40
FILES = {
    "cache.py": "def save():\r\n    return False\r\n# def absent(): pass\r\n",
    "names.py": "class A:\n    def save(self): pass\nclass B:\n    def save(self): pass\n",
    "π.py": "# Café ☕\u2028same line\ndef π():\n    return '🐍'\n",
}
INDEX = build_index(FILES)
ITEM = {
    "sha": SHA,
    "path": "cache.py",
    "symbol": "save",
    "kind": "definition",
    "start": 1,
    "end": 2,
    "quote": "def save():\n    return False",
    "claim": "",
}


def test_false_behaviour_is_never_observed_even_if_mislabeled():
    observation = check(FILES, INDEX, SHA, ITEM)
    assert observation["status"] == "observed" and observation["claim"]
    for kind in ["behaviour", "definition", "excerpt"]:
        result = check(FILES, INDEX, SHA, dict(ITEM, kind=kind, claim="save always returns True"))
        assert result["status"] == "inferred"
        assert result["detail"]


@pytest.mark.parametrize(
    ("changed", "expected"),
    [
        ({"path": "absent.py"}, "insufficient"),
        ({"sha": "2" * 40}, "insufficient"),
        ({"start": 0}, "contradicted"),
        ({"start": True}, "contradicted"),
        ({"end": 5}, "contradicted"),
        ({"quote": "def save():\n    return True"}, "contradicted"),
        ({"start": 3, "end": 3, "quote": "# def absent(): pass", "symbol": "absent"}, "contradicted"),
        (
            {"path": "names.py", "start": 2, "end": 2, "quote": "    def save(self): pass"},
            "insufficient",
        ),
        (
            {
                "path": "names.py",
                "symbol": "A.save",
                "start": 2,
                "end": 2,
                "quote": "    def save(self): pass",
            },
            "observed",
        ),
        ({"start": 2, "end": 2, "quote": "    return False"}, "contradicted"),
        ({"symbol": "unknown", "kind": "behaviour"}, "insufficient"),
    ],
)
def test_offsets_quotes_scope_and_revision(changed, expected):
    response = check(FILES, INDEX, SHA, {**ITEM, **changed})
    assert response["status"] == expected
    assert response["detail"]


def test_unicode_line_numbers_are_source_lines_not_text_paragraphs():
    hit = rank(INDEX, FILES, "π.py")[0]
    assert hit["path"] == "π.py"
    assert hit["end"] == 3
    assert hit["quote"].endswith("return '🐍'")
    result = check(FILES, INDEX, SHA, dict(hit, sha=SHA, kind="definition", claim=""))
    assert result["status"] == "observed"


def test_stale_index_cannot_verify_mutated_file():
    changed = {**FILES, "cache.py": "# no function here\n"}
    forged = dict(ITEM, quote="# no function here", end=1)
    assert check(changed, INDEX, SHA, forged)["status"] == "insufficient"


def test_failures_after_twelve_and_review_limit():
    rows = check_all(FILES, INDEX, SHA, [ITEM] * 12 + [dict(ITEM, quote="invented"), ITEM], limit=13)
    assert len(rows) == 14
    assert rows[12]["status"] == "contradicted"
    assert rows[13]["status"] == "insufficient"
    assert "limit" in rows[13]["detail"].lower()
    expired = check_all(FILES, INDEX, SHA, [ITEM], timeout_s=0)
    assert expired[0]["status"] == "insufficient"
    assert "time" in expired[0]["detail"].lower()
