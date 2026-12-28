"""Journey configuration rules that need no database (issue #42)."""

from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config_schemas import CountryCreate, MaterialCreate, Phase, Task, TaskCreate
from app.database import get_connection
from app.journey_config import is_final_task_validated, publish_issues
from app.main import app

ARCHIVED = datetime(2026, 12, 1)


def make_task(task_id: int, is_final: bool = False, archived: bool = False) -> Task:
    return Task(
        id=task_id,
        name=f"Tarea {task_id}",
        description=None,
        order=task_id,
        is_milestone=is_final,
        is_mandatory=True,
        requires_validation=is_final,
        is_final=is_final,
        archived_at=ARCHIVED if archived else None,
        is_new=False,
    )


def make_phase(
    phase_id: int, tasks: list[Task], archived: bool = False, name: str = ""
) -> Phase:
    return Phase(
        id=phase_id,
        name=name or f"Fase {phase_id}",
        order=phase_id,
        archived_at=ARCHIVED if archived else None,
        tasks=tasks,
    )


def codes(phases: list[Phase]) -> list[str]:
    return [issue.code for issue in publish_issues(phases)]


def test_complete_version_can_be_published() -> None:
    phases = [
        make_phase(1, [make_task(1)]),
        make_phase(2, [make_task(2, is_final=True)]),
    ]

    assert publish_issues(phases) == []


def test_version_without_phases() -> None:
    assert codes([]) == ["no_phases"]


def test_every_problem_is_reported_at_once() -> None:
    phases = [make_phase(1, [], name="Papeles"), make_phase(2, [])]

    issues = publish_issues(phases)

    assert [issue.code for issue in issues] == [
        "empty_phase",
        "empty_phase",
        "missing_final_task",
    ]
    assert issues[0].message == (
        'La fase "Papeles" no tiene tareas. Añade al menos una antes de publicar.'
    )


def test_more_than_one_final_task_names_them() -> None:
    phases = [
        make_phase(1, [make_task(1, is_final=True)]),
        make_phase(2, [make_task(2, is_final=True)]),
    ]

    issues = publish_issues(phases)

    assert [issue.code for issue in issues] == ["multiple_final_tasks"]
    assert '2 ("Tarea 1", "Tarea 2")' in issues[0].message


def test_archived_work_counts_as_gone() -> None:
    phases = [
        make_phase(1, [make_task(1, archived=True)]),
        make_phase(
            2, [make_task(2, is_final=True), make_task(3, is_final=True, archived=True)]
        ),
        make_phase(3, [], archived=True),
    ]

    assert codes(phases) == ["empty_phase"]


def test_only_archived_phases_means_no_phases() -> None:
    assert codes([make_phase(1, [make_task(1, is_final=True)], archived=True)]) == [
        "no_phases"
    ]


@pytest.mark.parametrize(
    ("is_milestone", "requires_validation", "expected"),
    [
        (True, True, True),
        (True, False, False),
        (False, True, False),
        (False, False, False),
    ],
)
def test_final_task_must_be_a_validated_milestone(
    is_milestone: bool, requires_validation: bool, expected: bool
) -> None:
    task = TaskCreate(
        name="Empieza a trabajar",
        order=1,
        is_final=True,
        is_milestone=is_milestone,
        requires_validation=requires_validation,
    )

    assert is_final_task_validated(task) is expected


def test_task_defaults_follow_the_contract() -> None:
    task = TaskCreate.model_validate({"name": "Pasaporte", "order": 1})

    assert (
        task.is_milestone,
        task.is_mandatory,
        task.requires_validation,
        task.is_final,
    ) == (
        False,
        True,
        False,
        False,
    )
    assert is_final_task_validated(task)


def test_country_code_is_stored_in_capitals() -> None:
    assert CountryCreate(code=" fi ", name=" Finlandia ").model_dump() == {
        "code": "FI",
        "name": "Finlandia",
    }


@pytest.mark.parametrize("code", ["F", "FIN", "F1", ""])
def test_country_code_needs_two_letters(code: str) -> None:
    with pytest.raises(ValidationError):
        CountryCreate(code=code, name="Finlandia")


@pytest.mark.parametrize("url", ["drive.google.com/x", "ftp://x", "https://"])
def test_material_needs_a_web_link(url: str) -> None:
    with pytest.raises(ValidationError):
        MaterialCreate(title="Guía", type="pdf", url=url)


def test_final_task_not_validated_is_rejected_before_touching_the_database() -> None:
    class NoDatabase:
        def execute(self, *args, **kwargs):
            raise AssertionError("no debería llegar a la BBDD")

    app.dependency_overrides[get_connection] = NoDatabase
    try:
        response = TestClient(app).post(
            "/admin/phases/1/tasks",
            json={"name": "Empieza a trabajar", "order": 1, "isFinal": True},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422
    assert response.json()["detail"][0]["code"] == "final_task_not_validated"


NULL = "Pasa\0porte"


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("POST", "/admin/countries", {"code": "FI", "name": NULL}),
        ("PATCH", "/admin/programs/1", {"name": NULL}),
        ("PATCH", "/admin/phases/1", {"name": NULL}),
        (
            "POST",
            "/admin/phases/1/tasks",
            {"name": "X", "order": 1, "description": NULL},
        ),
        ("PATCH", "/admin/tasks/1", {"description": NULL}),
        (
            "POST",
            "/admin/tasks/1/materials",
            {"title": NULL, "type": "pdf", "url": "https://example.com"},
        ),
        ("PATCH", "/admin/materials/1", {"url": "https://example.com/\0"}),
        ("POST", "/admin/phases/1/archive", {"reason": NULL}),
        ("POST", "/admin/teachers/X/extra-tasks", {"name": "X", "message": NULL}),
        ("POST", "/admin/validations/1", {"decision": "rechazada", "note": NULL}),
    ],
)
def test_a_null_character_is_invalid_in_every_text(
    method: str, path: str, body: dict
) -> None:
    app.dependency_overrides[get_connection] = lambda: None
    try:
        response = TestClient(app).request(method, path, json=body)
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422
    assert "carácter no válido" in response.json()["detail"][0]["msg"]
