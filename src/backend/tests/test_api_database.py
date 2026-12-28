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
from app.journey import TeacherCase, with_phase_states
from app.journey_data import find_case, load_journey
from app.main import app
from app.pace_data import PROGRAM_HISTORY, fetch_pace_thresholds, history_phases
from app.schemas import JourneyTask
from app.teachers import unmark_task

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
    response = client.get("/teachers/PN-ZZZZZZ/journey")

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
    other_program_id = database.execute(
        "SELECT min(id) AS id FROM programa WHERE id <> %(id)s",
        {"id": journey["programId"]},
    ).fetchone()["id"]

    def queue(**params: str | int) -> set[int]:
        items = client.get("/admin/validations", params=params).json()
        return {item["progressId"] for item in items}

    assert progress_id in queue(programId=journey["programId"])
    assert progress_id in queue(phaseId=phase_id)
    assert progress_id not in queue(programId=other_program_id)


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


def test_overview_lists_open_cases_with_their_current_phase(
    client: TestClient, database: psycopg.Connection
) -> None:
    open_cases = database.execute(
        "SELECT count(*) AS total FROM profesor WHERE estado IN ('activa', 'pausada')"
    ).fetchone()["total"]

    overview = client.get("/admin/overview").json()

    assert len(overview["teachers"]) == open_cases
    assert {row["status"] for row in overview["teachers"]} <= {"activa", "pausada"}
    with_phase = [row for row in overview["teachers"] if row["phaseId"] is not None]
    assert sum(item["teachers"] for item in overview["distribution"]) == len(with_phase)
    assert set(overview["counts"]) == {"on_track", "slow", "stalled"}
    assert "name" not in overview["teachers"][0]


def test_overview_filters_by_program(
    client: TestClient, database: psycopg.Connection
) -> None:
    creche_id = database.execute(
        "SELECT id FROM programa WHERE nombre = 'Crèche'"
    ).fetchone()["id"]

    creche = client.get("/admin/overview", params={"programId": creche_id}).json()

    assert creche["teachers"]
    assert {row["programId"] for row in creche["teachers"]} == {creche_id}
    assert {item["programId"] for item in creche["distribution"]} == {creche_id}


def test_teacher_file_has_her_journey_and_case_dates(
    client: TestClient, database: psycopg.Connection
) -> None:
    case = database.execute(
        "SELECT codigo, fecha_inicio, estado_desde FROM profesor WHERE estado = 'activa' ORDER BY id LIMIT 1"
    ).fetchone()

    response = client.get(f"/admin/teachers/{case['codigo']}")

    assert response.status_code == 200
    file = response.json()
    assert file["teacherCode"] == case["codigo"]
    assert file["startedAt"] == case["fecha_inicio"].isoformat()
    assert file["statusSince"] == case["estado_desde"].isoformat()
    assert len(file["phases"]) == 6
    assert client.get("/admin/teachers/PN-ZZZZZZ").status_code == 404


@pytest.mark.parametrize(
    ("method", "url"),
    [
        ("get", "/admin/validations?phaseId=99999999999"),
        ("post", "/admin/validations/99999999999"),
        ("put", "/teachers/PN-ZZZZZZ/tasks/99999999999"),
    ],
)
def test_ids_out_of_range_are_422_not_500(
    client: TestClient, method: str, url: str
) -> None:
    body = {"decision": "validada"} if method == "post" else {"isCompleted": True}
    response = client.request(
        method.upper(), url, json=body if method != "get" else None
    )

    assert response.status_code == 422


def test_undoing_the_final_task_is_409_if_she_has_another_open_case(
    client: TestClient, database: psycopg.Connection
) -> None:
    # Only checks the 409. The rollback of the request is not covered here: the fixture replaces
    # get_connection, so its "with connection" never runs. It was checked by hand against the API.
    case = find_one(database, FINAL_TASK_OF_OPEN_CASE)
    task_url = f"/teachers/{case['code']}/tasks/{case['task_id']}"
    progress_id = find_task(
        client.put(task_url, json={"isCompleted": True}).json(), case["task_id"]
    )["progressId"]
    client.post(f"/admin/validations/{progress_id}", json={"decision": "validada"})
    database.execute(
        """
        INSERT INTO profesor (usuario_id, codigo, programa_id, programa_version_id,
                              fecha_inicio, estado, estado_desde, origen)
        SELECT p.usuario_id, 'PN-TESTZZ', v.programa_id, v.id, current_date, 'activa', current_date, 'app'
        FROM profesor p
        JOIN programa_version v ON v.programa_id <> p.programa_id AND v.estado = 'publicada'
        WHERE p.codigo = %(code)s
        LIMIT 1
        """,
        {"code": case["code"]},
    )

    undone = client.post(
        f"/admin/validations/{progress_id}", json={"decision": "completada"}
    )

    assert undone.status_code == 409
    assert undone.json()["detail"][0]["code"] == "another_open_case"


def test_the_overview_shows_which_task_is_slow_and_counts_every_pace(
    client: TestClient,
) -> None:
    """The seed has teachers with a slow task alert."""
    overview = client.get("/admin/overview").json()

    rows = overview["teachers"]
    with_alert = [row for row in rows if row["pace"] in ("slow", "stalled")]
    assert with_alert
    assert {row["teacherCode"] for row in rows if row["slowTaskName"]} == {
        row["teacherCode"] for row in with_alert
    }
    for pace, total in overview["counts"].items():
        assert total == sum(row["pace"] == pace for row in rows)


def test_the_file_and_the_journey_agree_with_the_overview(client: TestClient) -> None:
    rows = client.get("/admin/overview").json()["teachers"]
    row = next(row for row in rows if row["pace"] == "stalled")

    file = client.get(f"/admin/teachers/{row['teacherCode']}").json()
    journey = client.get(f"/teachers/{row['teacherCode']}/journey").json()

    assert (file["pace"], file["slowTaskName"]) == ("stalled", row["slowTaskName"])
    assert journey["pace"] == "stalled"
    slow_tasks = [
        task["name"]
        for phase in file["phases"]
        for task in phase["tasks"]
        if task["pace"] == "stalled"
    ]
    assert row["slowTaskName"] == slow_tasks[0]


def test_paused_cases_have_no_pace(client: TestClient) -> None:
    rows = client.get("/admin/overview").json()["teachers"]
    paused = [row for row in rows if row["status"] == "pausada"]

    assert paused
    assert all(row["pace"] is None and row["slowTaskName"] is None for row in paused)


def test_copies_of_a_task_share_the_history_of_the_original(
    database: psycopg.Connection,
) -> None:
    """A task copied into a new version keeps its colour (ADR-010)."""
    case = find_case(database, find_one(database, UNTOUCHED_VALIDATION_TASK)["code"])
    before = fetch_pace_thresholds(database, {case.version_id})
    original_id = next(task_id for task_id, usual in before.items() if usual)
    copy_id = database.execute(
        """
        INSERT INTO tarea (fase_id, nombre, orden, origen_id)
        SELECT fase_id, nombre, 99, id FROM tarea WHERE id = %(id)s RETURNING id
        """,
        {"id": original_id},
    ).fetchone()["id"]

    assert original_id != copy_id
    after = fetch_pace_thresholds(database, {case.version_id})
    assert after[copy_id] == before[original_id]


REJECT_ON_DATES = """
UPDATE progreso
SET estado = 'rechazada', nota = 'Falta la firma', validada_por = 1,
    fecha_real = %(handed_in)s, validada_en = %(reviewed)s
WHERE profesor_id = %(case_id)s AND tarea_id = %(task_id)s
"""


def test_a_late_rejection_is_read_from_the_database(
    client: TestClient, database: psycopg.Connection
) -> None:
    """She hands it in on the first day of the phase, so all the delay is the team's."""
    rows = client.get("/admin/overview").json()["teachers"]
    code = next(row["teacherCode"] for row in rows if row["pace"] == "stalled")
    case = find_case(database, code)
    today = date.today()
    journey = load_journey(database, case, today)
    phase = next(p for p in journey.phases if p.id == journey.current_phase_id)
    task = next(t for t in phase.tasks if t.pace == "stalled")
    client.put(f"/teachers/{code}/tasks/{task.id}", json={"isCompleted": True})
    params = {
        "case_id": case.id,
        "task_id": task.id,
        "handed_in": phase.started_at,
        "reviewed": today,
    }
    database.execute(REJECT_ON_DATES, params)

    reviewed = find_task(client.get(f"/teachers/{code}/journey").json(), task.id)

    assert (reviewed["progressStatus"], reviewed["pace"]) == ("rechazada", "on_track")


# A case with its first phase finished; the test turns one of its tasks back into pending.
FIRST_PHASE_DONE = """
SELECT p.codigo AS code, p.id AS case_id, f.id AS phase_id, max(t.id) AS task_id,
       max(g.fecha_real) AS done_at
FROM profesor p
JOIN fase f     ON f.programa_version_id = p.programa_version_id AND f.orden = 1
JOIN tarea t    ON t.fase_id = f.id AND t.profesor_id IS NULL AND t.obligatoria
               AND t.archivado_en IS NULL
LEFT JOIN progreso g ON g.tarea_id = t.id AND g.profesor_id = p.id
WHERE p.estado = 'activa'
GROUP BY p.id, f.id
HAVING count(*) = count(g.id) AND count(*) > 1
ORDER BY p.id
LIMIT 1
"""


@pytest.mark.parametrize("archived_table", ["tarea", "fase"])
def test_archiving_what_she_had_left_starts_the_next_phase_that_day(
    client: TestClient, database: psycopg.Connection, archived_table: str
) -> None:
    """Her journey and the history behind the thresholds must agree on the date."""
    case = find_one(database, FIRST_PHASE_DONE)
    archived_at = case["done_at"] + timedelta(days=30)
    database.execute(
        "DELETE FROM progreso WHERE profesor_id = %(case_id)s AND tarea_id = %(task_id)s",
        case,
    )
    archived_id = case["task_id"] if archived_table == "tarea" else case["phase_id"]
    database.execute(
        f"UPDATE {archived_table} SET archivado_en = %(at)s, motivo_archivo = 'Prueba' WHERE id = %(id)s",
        {"at": archived_at, "id": archived_id},
    )

    journey = client.get(f"/teachers/{case['code']}/journey").json()

    second = next(phase for phase in journey["phases"] if phase["order"] == 2)
    assert second["startedAt"] == archived_at.isoformat()
    assert case["task_id"] not in {
        task["id"] for phase in journey["phases"] for task in phase["tasks"]
    }

    teacher = find_case(database, case["code"])
    rows = [
        row
        for row in database.execute(
            PROGRAM_HISTORY, {"version_ids": [teacher.version_id]}
        ).fetchall()
        if row["case_id"] == teacher.id
    ]
    history = with_phase_states(history_phases(rows), teacher.start_date)
    assert history[1].started_at == archived_at


FINNISH_PRIMARIA = """
WITH country AS (
    INSERT INTO pais (codigo, nombre) VALUES ('FI', 'Finlandia') RETURNING id
), program AS (
    INSERT INTO programa (pais_id, nombre) SELECT id, 'Primaria' FROM country RETURNING id
), version AS (
    INSERT INTO programa_version (programa_id, numero, estado, publicada_en)
    SELECT id, 1, 'publicada', now() FROM program RETURNING id, programa_id
)
INSERT INTO fase (programa_version_id, nombre, orden)
SELECT id, 'Idioma finés', 1 FROM version
RETURNING (SELECT programa_id FROM version) AS program_id
"""


def test_overview_keeps_same_named_programs_of_different_countries_apart(
    client: TestClient, database: psycopg.Connection
) -> None:
    finnish_id = database.execute(FINNISH_PRIMARIA).fetchone()["program_id"]
    irish_id = database.execute(
        "SELECT pr.id FROM programa pr JOIN pais pa ON pa.id = pr.pais_id "
        "WHERE pr.nombre = 'Primaria' AND pa.codigo = 'IE'"
    ).fetchone()["id"]

    overview = client.get("/admin/overview").json()
    irish_first_phase = next(
        item
        for item in overview["distribution"]
        if item["programId"] == irish_id and item["order"] == 1
    )
    finnish_first_phase = next(
        item
        for item in overview["distribution"]
        if item["programId"] == finnish_id and item["order"] == 1
    )
    assert (irish_first_phase["country"], irish_first_phase["phaseName"]) == (
        "IE",
        "Papeles",
    )
    assert irish_first_phase["teachers"] > 0
    assert (finnish_first_phase["country"], finnish_first_phase["teachers"]) == (
        "FI",
        0,
    )

    irish_only = client.get("/admin/overview", params={"programId": irish_id}).json()
    assert {row["programId"] for row in irish_only["teachers"]} == {irish_id}
    assert {item["programId"] for item in irish_only["distribution"]} == {irish_id}
    assert {row["country"] for row in irish_only["teachers"]} == {"IE"}


@pytest.mark.parametrize("bad_code", ["PN-12%003456", "not-a-code", "PN-0OOOOO"])
def test_malformed_teacher_codes_are_422(client: TestClient, bad_code: str) -> None:
    assert client.get(f"/teachers/{bad_code}/journey").status_code == 422
    assert client.get(f"/admin/teachers/{bad_code}").status_code == 422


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
