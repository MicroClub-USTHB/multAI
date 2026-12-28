"""The reason a member gives when asking to remove a photo."""

import pytest
from pydantic import ValidationError

from app.schema.request.mobile.photo_approval import PhotoApprovalRequest


def _request(**fields: str) -> PhotoApprovalRequest:
    return PhotoApprovalRequest.model_validate({"decision": "rejected", **fields})


@pytest.mark.parametrize("reason", ["looks", "privacy", "not_me"])
def test_a_listed_reason_needs_no_note(reason: str) -> None:
    assert _request(reason=reason).note is None


def test_older_apps_send_no_reason() -> None:
    assert _request().reason is None


def test_other_needs_a_note() -> None:
    assert _request(reason="other", note="  My badge  ").note == "My badge"
    with pytest.raises(ValidationError):
        _request(reason="other")
    with pytest.raises(ValidationError):
        _request(reason="other", note="   ")


def test_unknown_reasons_and_long_notes_are_refused() -> None:
    with pytest.raises(ValidationError):
        _request(reason="boring")
    with pytest.raises(ValidationError):
        _request(reason="other", note="x" * 301)
