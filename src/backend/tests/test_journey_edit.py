"""Rules for editing the journey that need no database (issue #42)."""

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.config_schemas import CountryUpdate, MaterialUpdate, PhaseUpdate, TaskUpdate
from app.journey_edit import ensure_only_texts_change
from app.main import app

CURRENT_TASK = {
    "name": "Pasaporte",
    "description": None,
    "is_milestone": True,
    "is_mandatory": True,
    "requires_validation": True,
    "is_final": False,
}


def test_only_the_sent_fields_change() -> None:
    changes = TaskUpdate.model_validate({"description": None, "isMandatory": False})

    assert changes.model_dump(exclude_unset=True) == {
        "description": None,
        "is_mandatory": False,
    }


@pytest.mark.parametrize(
    ("model", "body"),
    [
        (CountryUpdate, {"name": None}),
        (CountryUpdate, {"isActive": None}),
        (PhaseUpdate, {"name": "   "}),
        (TaskUpdate, {"isFinal": None}),
        (MaterialUpdate, {"url": "javascript:alert(1)"}),
        (MaterialUpdate, {"type": None}),
    ],
)
def test_invalid_values_are_rejected(model, body: dict) -> None:
    with pytest.raises(ValidationError):
        model.model_validate(body)


def test_fields_that_are_not_editable_are_rejected() -> None:
    with pytest.raises(ValidationError):
        TaskUpdate.model_validate({"order": 3})
    with pytest.raises(ValidationError):
        CountryUpdate.model_validate({"code": "FR"})


def test_published_task_accepts_texts_and_repeated_values() -> None:
    ensure_only_texts_change(CURRENT_TASK, {**CURRENT_TASK, "name": "DNI"})


def test_published_task_rejects_a_structural_change() -> None:
    with pytest.raises(HTTPException) as error:
        ensure_only_texts_change(CURRENT_TASK, {"name": "DNI", "is_mandatory": False})

    assert error.value.status_code == 409
    assert error.value.detail[0]["code"] == "structural_change_published"


@pytest.mark.parametrize("method", ["PATCH", "DELETE"])
def test_browser_may_edit_and_delete(method: str) -> None:
    """Without these methods in CORS the browser blocks the request before it reaches the API."""
    cors = next(m for m in app.user_middleware if "allow_methods" in m.kwargs)

    assert method in cors.kwargs["allow_methods"]
