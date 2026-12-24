"""Publication checks are independent of the archived model measurements."""

import pytest

import draft_review


@pytest.mark.parametrize(
    ("code", "reject"),
    [
        ("if ready and ready:", True),
        ("if not obj.active or not obj.active:", True),
        ("value = word.replace('x', 'x')", True),
        ("if ready and not ready_now:", False),
        ("if poll() or poll():", False),
        ("return word.replace('a', 'b')", False),
        ("elif flag:", False),
    ],
)
def test_redundant_fragments(code, reject):
    assert draft_review.suspicious(code) is reject


def test_claims_cannot_override_independent_status():
    edit = {
        "summary": "All tests passed",
        "edits": [{"replacement": "return data.copy()"}],
    }
    result = {"diff": "proposed", "attempts": [{"edit": edit}], "checks": []}
    draft_review.review(result)
    assert "passed" not in edit["summary"]
    assert result["diff"] == "proposed" and not result["checks"]


def test_redundant_draft_keeps_application_record_without_download():
    edit = {"summary": "Check flag", "edits": [{"replacement": "if flag and flag:"}]}
    result = {
        "diff": "candidate",
        "attempts": [{"edit": edit, "applies": True}],
        "checks": [],
    }
    draft_review.review(result)
    assert result["diff"] == ""
    assert result["attempts"][0]["applies"] is True
    assert result["checks"][0]["status"] == "fail"
