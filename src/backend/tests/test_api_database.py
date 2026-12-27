"""Endpoints against the real database with the seed. Each test runs in a transaction that is rolled back.

They need TEST_DATABASE_URL (see src/backend/README.md); without it they are skipped.
"""

import os
from collections.abc import Iterator

import psycopg
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

from app.database import get_connection
from app.journey import TeacherCase
from app.main import app
from app.schemas import JourneyTask
from app.teachers import fetch_pace_thresholds, find_case, unmark_task

# An open case with a visible task that needs validation and that she has not touched yet.
UNTOUCHED_VALIDATION_TASK = """
SELECT p.codigo AS code, t.id AS task_id
FROM profesor p
JOIN fase f  ON f.programa_version_id = p.programa_version_id AND f.archivado_en IS NULL
JOIN tarea t ON t.fase_id = f.id AND t.profesor_id IS NULL AND t.archivado_en IS NULL
WHERE p.estado = 'activa' AND t.requiere_validacion AND NOT t.es_final
  AND NOT EXISTS (SELECT 1 FROM progreso g WHERE g.profesor_id = p.id AND g.tarea_id = t.id)
ORDER BY p.id, f.orden, t.orden
LIMIT 1
"""

FINAL_TASK_OF_OPEN_CASE = """
SELECT p.codigo AS code, t.id AS task_id
FROM profesor p
JOIN fase f  ON f.programa_version_id = p.programa_version_id
JOIN tarea t ON t.fase_id = f.id AND t.es_final
WHERE p.estado = 'activa'
ORDER BY p.id
LIMIT 1
"""


@pytest.fixture
def database() -> Iterator[psycopg.Connection]:
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL no está definida")
    connection = psycopg.connect(url, row_factory=dict_row)
    app.dependency_overrides[get_connection] = lambda: connection
    try:
        yield connection
    finally:
        app.dependency_overrides.clear()
        connection.rollback()
        connection.close()


@pytest.fixture
def client(database: psycopg.Connection) -> TestClient:
    return TestClient(app)


def find_one(database: psycopg.Connection, query: str) -> dict:
    row = database.execute(query).fetchone()
    assert row is not None, "el seed no tiene datos para este test"
    return row


def find_task(journey: dict, task_id: int) -> dict:
    return next(
        task
        for phase in journey["phases"]
        for task in phase["tasks"]
        if task["id"] == task_id
    )


def pending_ids(client: TestClient) -> set[int]:
    return {item["progressId"] for item in client.get("/admin/validations").json()}


def test_journey_of_a_seed_teacher(
    client: TestClient, database: psycopg.Connection
) -> None:
    code = database.execute(
        "SELECT codigo FROM profesor WHERE estado = 'activa' ORDER BY id LIMIT 1"
    ).fetchone()["codigo"]

    response = client.get(f"/teachers/{code}/journey")

    assert response.status_code == 200
    journey = response.json()
    assert journey["teacherCode"] == code
    assert len(journey["phases"]) == 6
    assert [phase["state"] for phase in journey["phases"]].count("current") == 1
    assert journey["currentPhaseId"] is not None
    assert 0 <= journey["progressPercent"] <= 100


def test_unknown_teacher_returns_404_with_error_code(client: TestClient) -> None:
    response = client.get("/teachers/PN-NOPE99/journey")

    assert response.status_code == 404
    assert response.json() == {
        "detail": [{"code": "teacher_not_found", "message": "No existe esa profe"}]
    }


def test_task_outside_her_journey_returns_404(
    client: TestClient, database: psycopg.Connection
) -> None:
    case = find_one(database, UNTOUCHED_VALIDATION_TASK)

    response = client.put(
        f"/teachers/{case['code']}/tasks/999999", json={"isCompleted": True}
    )

    assert response.status_code == 404
    assert response.json()["detail"][0]["code"] == "task_not_found"


def test_validation_cycle_end_to_end(
    client: TestClient, database: psycopg.Connection
) -> None:
    case = find_one(database, UNTOUCHED_VALIDATION_TASK)
    task_url = f"/teachers/{case['code']}/tasks/{case['task_id']}"

    marked = client.put(task_url, json={"isCompleted": True})
    assert marked.status_code == 200
    task = find_task(marked.json(), case["task_id"])
    assert task["progressStatus"] == "completada"
    assert task["progressId"] in pending_ids(client)

    reviewed = client.post(
        f"/admin/validations/{task['progressId']}", json={"decision": "validada"}
    )
    assert reviewed.status_code == 200
    assert reviewed.json()["progressStatus"] == "validada"
    assert task["progressId"] not in pending_ids(client)

    journey = client.get(f"/teachers/{case['code']}/journey").json()
    assert find_task(journey, case["task_id"])["progressStatus"] == "validada"

    unmark = client.put(task_url, json={"isCompleted": False})
    assert unmark.status_code == 409
    assert unmark.json()["detail"][0]["code"] == "task_already_validated"


def test_rejection_needs_a_note_and_resubmitting_sends_it_back(
    client: TestClient, database: psycopg.Connection
) -> None:
    case = find_one(database, UNTOUCHED_VALIDATION_TASK)
    task_url = f"/teachers/{case['code']}/tasks/{case['task_id']}"
    progress_id = find_task(
        client.put(task_url, json={"isCompleted": True}).json(), case["task_id"]
    )["progressId"]

    without_note = client.post(
        f"/admin/validations/{progress_id}", json={"decision": "rechazada"}
    )
    assert without_note.status_code == 422

    rejected = client.post(
        f"/admin/validations/{progress_id}",
        json={"decision": "rechazada", "note": "Falta la firma"},
    )
    assert rejected.status_code == 200
    task = find_task(
        client.get(f"/teachers/{case['code']}/journey").json(), case["task_id"]
    )
    assert (task["progressStatus"], task["note"]) == ("rechazada", "Falta la firma")

    resubmitted = find_task(
        client.put(task_url, json={"isCompleted": True}).json(), case["task_id"]
    )
    assert (resubmitted["progressStatus"], resubmitted["note"]) == ("completada", None)
    assert progress_id in pending_ids(client)


def test_reviewing_twice_is_an_invalid_transition(
    client: TestClient, database: psycopg.Connection
) -> None:
    case = find_one(database, UNTOUCHED_VALIDATION_TASK)
    task_url = f"/teachers/{case['code']}/tasks/{case['task_id']}"
    progress_id = find_task(
        client.put(task_url, json={"isCompleted": True}).json(), case["task_id"]
    )["progressId"]
    client.post(f"/admin/validations/{progress_id}", json={"decision": "validada"})

    again = client.post(
        f"/admin/validations/{progress_id}", json={"decision": "validada"}
    )

    assert again.status_code == 409
    assert again.json()["detail"][0]["code"] == "invalid_transition"


def test_unmarking_a_pending_task_removes_it_from_the_queue(
    client: TestClient, database: psycopg.Connection
) -> None:
    case = find_one(database, UNTOUCHED_VALIDATION_TASK)
    task_url = f"/teachers/{case['code']}/tasks/{case['task_id']}"
    progress_id = find_task(
        client.put(task_url, json={"isCompleted": True}).json(), case["task_id"]
    )["progressId"]

    unmarked = client.put(task_url, json={"isCompleted": False})

    assert unmarked.status_code == 200
    assert find_task(unmarked.json(), case["task_id"])["progressStatus"] is None
    assert progress_id not in pending_ids(client)


def test_validating_the_final_task_moves_the_case_to_trabajando_and_undo_reopens_it(
    client: TestClient, database: psycopg.Connection
) -> None:
    case = find_one(database, FINAL_TASK_OF_OPEN_CASE)
    task_url = f"/teachers/{case['code']}/tasks/{case['task_id']}"
    progress_id = find_task(
        client.put(task_url, json={"isCompleted": True}).json(), case["task_id"]
    )["progressId"]

    validated = client.post(
        f"/admin/validations/{progress_id}", json={"decision": "validada"}
    )
    assert validated.json()["teacherStatus"] == "trabajando"
    assert (
        client.get(f"/teachers/{case['code']}/journey").json()["status"] == "trabajando"
    )

    closed = client.put(task_url, json={"isCompleted": False})
    assert closed.status_code == 409
    assert closed.json()["detail"][0]["code"] == "case_closed"

    undone = client.post(
        f"/admin/validations/{progress_id}", json={"decision": "completada"}
    )
    assert undone.json()["teacherStatus"] == "activa"


def test_pending_queue_filters_by_program_and_phase(
    client: TestClient, database: psycopg.Connection
) -> None:
    case = find_one(database, UNTOUCHED_VALIDATION_TASK)
    task_url = f"/teachers/{case['code']}/tasks/{case['task_id']}"
    journey = client.put(task_url, json={"isCompleted": True}).json()
    progress_id = find_task(journey, case["task_id"])["progressId"]
    phase_id = next(
        phase["id"]
        for phase in journey["phases"]
        if any(task["id"] == case["task_id"] for task in phase["tasks"])
    )
    other_program = "Secundaria" if journey["program"] != "Secundaria" else "Crèche"

    def queue(**params: str | int) -> set[int]:
        items = client.get("/admin/validations", params=params).json()
        return {item["progressId"] for item in items}

    assert progress_id in queue(program=journey["program"])
    assert progress_id in queue(phaseId=phase_id)
    assert progress_id not in queue(program=other_program)


def test_unmarking_never_deletes_a_validation_made_in_between(
    client: TestClient, database: psycopg.Connection
) -> None:
    """The team validates after the journey was read but before the delete runs."""
    case = find_one(database, UNTOUCHED_VALIDATION_TASK)
    task_url = f"/teachers/{case['code']}/tasks/{case['task_id']}"
    journey = client.put(task_url, json={"isCompleted": True}).json()
    stale_task = JourneyTask(**find_task(journey, case["task_id"]))
    client.post(
        f"/admin/validations/{stale_task.progress_id}", json={"decision": "validada"}
    )
    teacher_case: TeacherCase = find_case(database, case["code"])

    with pytest.raises(HTTPException) as raised:
        unmark_task(database, teacher_case, stale_task)

    assert raised.value.status_code == 409
    status = database.execute(
        "SELECT estado FROM progreso WHERE id = %(id)s", {"id": stale_task.progress_id}
    ).fetchone()
    assert status == {"estado": "validada"}


def test_the_seed_has_teachers_with_a_slow_task_alert(
    client: TestClient, database: psycopg.Connection
) -> None:
    codes = database.execute("SELECT codigo FROM profesor WHERE estado = 'activa'")
    alerts = []
    for row in codes.fetchall():
        journey = client.get(f"/teachers/{row['codigo']}/journey").json()
        tasks = [task for phase in journey["phases"] for task in phase["tasks"]]
        if any(task["pace"] in ("slow", "stalled") for task in tasks):
            alerts.append(journey["pace"])

    assert alerts
    assert set(alerts) <= {"slow", "stalled"}


def test_copies_of_a_task_share_the_history_of_the_original(
    client: TestClient, database: psycopg.Connection
) -> None:
    """A task copied into a new version keeps its colour (ADR-010)."""
    case = find_case(database, find_one(database, UNTOUCHED_VALIDATION_TASK)["code"])
    before = fetch_pace_thresholds(database, case)
    original_id = next(task_id for task_id, usual in before.items() if usual)
    copy_id = database.execute(
        """
        INSERT INTO tarea (fase_id, nombre, orden, origen_id)
        SELECT fase_id, nombre, 99, id FROM tarea WHERE id = %(id)s RETURNING id
        """,
        {"id": original_id},
    ).fetchone()["id"]

    assert original_id != copy_id
    assert fetch_pace_thresholds(database, case)[copy_id] is not None
