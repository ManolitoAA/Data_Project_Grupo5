"""Endpoints against the real database with the seed. Each test runs in a transaction that is rolled back.

They need TEST_DATABASE_URL (see src/backend/README.md); without it they are skipped.
"""

import os
from collections.abc import Iterator
from datetime import date, timedelta

import psycopg
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

from app.database import get_connection
from app.journey import TeacherCase
from app.main import app
from app.schemas import JourneyTask
from app.teachers import find_case, unmark_task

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


TEACHER_WITHOUT_CONTACTS = """
SELECT p.codigo AS code FROM profesor p
WHERE NOT EXISTS (SELECT 1 FROM contacto c WHERE c.profesor_id = p.id)
ORDER BY p.id LIMIT 1
"""

TEACHER_WITH_SEVERAL_CONTACTS = """
SELECT p.codigo AS code, count(*) AS total, max(c.fecha) AS last_date
FROM profesor p JOIN contacto c ON c.profesor_id = p.id
GROUP BY p.id HAVING count(*) > 1
ORDER BY p.id LIMIT 1
"""

TEACHER_WITH_CRM_CONTACT = """
SELECT p.codigo AS code FROM profesor p JOIN contacto c ON c.profesor_id = p.id
WHERE c.origen = 'crm'
ORDER BY p.id LIMIT 1
"""


def contacts_url(database: psycopg.Connection, teacher_query: str) -> str:
    return f"/admin/teachers/{find_one(database, teacher_query)['code']}/contacts"


def test_contacts_come_oldest_first_with_the_last_one(
    client: TestClient, database: psycopg.Connection
) -> None:
    teacher = find_one(database, TEACHER_WITH_SEVERAL_CONTACTS)

    body = client.get(f"/admin/teachers/{teacher['code']}/contacts").json()

    dates = [contact["date"] for contact in body["contacts"]]
    assert body["teacherCode"] == teacher["code"]
    assert len(dates) == teacher["total"]
    assert dates == sorted(dates)
    assert body["lastContact"] == body["contacts"][-1]
    assert body["lastContact"]["date"] == teacher["last_date"].isoformat()


def test_teacher_without_contacts_has_no_last_contact(
    client: TestClient, database: psycopg.Connection
) -> None:
    response = client.get(contacts_url(database, TEACHER_WITHOUT_CONTACTS))

    assert response.status_code == 200
    assert response.json()["lastContact"] is None
    assert response.json()["contacts"] == []


def test_crm_contacts_have_no_author(
    client: TestClient, database: psycopg.Connection
) -> None:
    body = client.get(contacts_url(database, TEACHER_WITH_CRM_CONTACT)).json()

    crm_contacts = [item for item in body["contacts"] if item["source"] == "crm"]
    assert crm_contacts
    assert all(item["by"] is None for item in crm_contacts)


def test_adding_a_contact_signs_it_and_makes_it_the_last_one(
    client: TestClient, database: psycopg.Connection
) -> None:
    url = contacts_url(database, TEACHER_WITH_SEVERAL_CONTACTS)
    before = client.get(url).json()["contacts"]
    today = date.today().isoformat()

    response = client.post(
        url, json={"date": today, "channel": "llamada", "note": " Duda resuelta "}
    )

    assert response.status_code == 201
    last_contact = response.json()["lastContact"]
    assert last_contact.pop("id") not in {contact["id"] for contact in before}
    assert last_contact == {
        "date": today,
        "channel": "llamada",
        "note": "Duda resuelta",
        "by": "Staff Demo 1",
        "source": "manual",
    }
    assert client.get(url).json() == response.json()
    assert len(response.json()["contacts"]) == len(before) + 1


def test_a_contact_logged_late_does_not_replace_the_last_one(
    client: TestClient, database: psycopg.Connection
) -> None:
    url = contacts_url(database, TEACHER_WITHOUT_CONTACTS)
    today = date.today()
    yesterday = today - timedelta(days=1)

    client.post(url, json={"date": today.isoformat(), "channel": "email"})
    body = client.post(
        url, json={"date": yesterday.isoformat(), "channel": "whatsapp", "note": "  "}
    ).json()

    assert body["lastContact"]["date"] == today.isoformat()
    assert body["contacts"][0]["note"] is None


def test_a_future_contact_is_rejected(
    client: TestClient, database: psycopg.Connection
) -> None:
    url = contacts_url(database, TEACHER_WITHOUT_CONTACTS)
    tomorrow = (date.today() + timedelta(days=1)).isoformat()

    response = client.post(url, json={"date": tomorrow, "channel": "llamada"})

    assert response.status_code == 409
    assert response.json()["detail"][0]["code"] == "contact_in_future"
    assert client.get(url).json()["contacts"] == []


@pytest.mark.parametrize(
    "body",
    [
        {"date": "2026-12-01", "channel": "fax"},
        {"date": "2026-12-01", "channel": "email", "note": "x" * 201},
        {"channel": "email"},
    ],
    ids=["canal desconocido", "nota de 201 caracteres", "sin fecha"],
)
def test_invalid_contacts_return_422(
    client: TestClient, database: psycopg.Connection, body: dict
) -> None:
    url = contacts_url(database, TEACHER_WITHOUT_CONTACTS)

    assert client.post(url, json=body).status_code == 422


def test_contacts_of_an_unknown_teacher_return_404(client: TestClient) -> None:
    url = "/admin/teachers/PN-NOPE99/contacts"
    contact = {"date": "2026-12-01", "channel": "email"}

    for response in (client.get(url), client.post(url, json=contact)):
        assert response.status_code == 404
        assert response.json()["detail"][0]["code"] == "teacher_not_found"
