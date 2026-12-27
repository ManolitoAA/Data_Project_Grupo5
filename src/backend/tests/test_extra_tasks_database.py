"""Extra tasks for one or many teachers, and undoing a send (issue #42), with the seed."""

import psycopg
from fastapi.testclient import TestClient

from tests.test_journey_config_database import (
    error_codes,
    find_one,
)

CRECHE_ID = 1
EXTRA = {
    "name": "Certificado nuevo",
    "description": "Lo piden desde enero",
    "message": "Irlanda pide un certificado nuevo",
    "requiresValidation": True,
}
UNDO = {"reason": "Al final no hace falta"}
PROGRAM_AUDIENCE = {"scope": "program", "programId": CRECHE_ID}

CASES_QUERY = """
SELECT codigo AS code, estado IN ('activa', 'pausada') AS is_open
FROM profesor WHERE programa_id = %(program_id)s ORDER BY id
"""


def fetch_codes(
    database: psycopg.Connection,
    is_open: bool,
    program_id: int = CRECHE_ID,
) -> list[str]:
    rows = database.execute(CASES_QUERY, {"program_id": program_id}).fetchall()
    return [row["code"] for row in rows if row["is_open"] is is_open]


def get_journey(client: TestClient, code: str) -> dict:
    return client.get(f"/teachers/{code}/journey").json()


def position(journey: dict) -> tuple:
    keys = ("currentPhaseId", "progressPercent", "daysInCurrentPhase", "status")
    return tuple(journey[key] for key in keys)


def tasks_named(journey: dict, name: str) -> list[dict]:
    return [t for p in journey["phases"] for t in p["tasks"] if t["name"] == name]


def news_messages(client: TestClient, code: str, news_type: str) -> list[str]:
    news = client.get(f"/teachers/{code}/news").json()
    return [item["message"] for item in news if item["type"] == news_type]


def send(client: TestClient, audience: dict = PROGRAM_AUDIENCE, **changes) -> dict:
    response = client.post(
        "/admin/extra-tasks", json=EXTRA | changes | {"audience": audience}
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_extra_task_for_one_teacher(
    client: TestClient,
    database: psycopg.Connection,
) -> None:
    code, other = fetch_codes(database, is_open=True)[:2]
    before = get_journey(client, code)

    response = client.post(f"/admin/teachers/{code}/extra-tasks", json=EXTRA)

    after = get_journey(client, code)
    current = next(p for p in after["phases"] if p["id"] == after["currentPhaseId"])
    assert response.status_code == 201
    assert response.json() == {
        "id": tasks_named(after, EXTRA["name"])[0]["id"],
        "teacherCode": code,
        "phaseName": current["name"],
        "name": EXTRA["name"],
    }
    assert EXTRA["name"] in [t["name"] for t in current["tasks"] if t["isExtra"]]
    assert position(after) == position(before)
    assert EXTRA["message"] in news_messages(client, code, "extraordinaria")
    assert tasks_named(get_journey(client, other), EXTRA["name"]) == []
    assert client.get("/admin/extra-tasks").json() == []


def test_closed_or_unknown_teacher(
    client: TestClient,
    database: psycopg.Connection,
) -> None:
    closed = client.post(
        f"/admin/teachers/{fetch_codes(database, is_open=False)[0]}/extra-tasks",
        json=EXTRA,
    )
    unknown = client.post("/admin/teachers/PN-NOPE00/extra-tasks", json=EXTRA)

    assert (closed.status_code, error_codes(closed)) == (409, ["case_closed"])
    assert (unknown.status_code, error_codes(unknown)) == (404, ["teacher_not_found"])


def test_teacher_without_current_phase(
    client: TestClient,
    database: psycopg.Connection,
) -> None:
    code = fetch_codes(database, is_open=True)[0]
    # Nothing left to do: every task of her journey stops being mandatory.
    database.execute(
        "UPDATE tarea SET obligatoria = false WHERE fase_id IN (SELECT f.id FROM fase f "
        "JOIN profesor p ON p.programa_version_id = f.programa_version_id "
        "WHERE p.codigo = %(code)s)",
        {"code": code},
    )

    response = client.post(f"/admin/teachers/{code}/extra-tasks", json=EXTRA)

    assert (response.status_code, error_codes(response)) == (409, ["no_current_phase"])


def test_mass_send_reaches_every_open_case_of_the_program(
    client: TestClient,
    database: psycopg.Connection,
) -> None:
    open_codes = fetch_codes(database, is_open=True)
    untouched = fetch_codes(database, is_open=False) + fetch_codes(
        database, is_open=True, program_id=2
    )
    before = {code: get_journey(client, code) for code in open_codes}
    announced = client.get("/admin/extra-tasks/audience", params=PROGRAM_AUDIENCE)

    result = send(client)

    assert result == announced.json() == {"teacherCount": len(open_codes)}
    for code in open_codes:
        after = get_journey(client, code)
        assert len(tasks_named(after, EXTRA["name"])) == 1
        assert position(after) == position(before[code])
        assert (
            news_messages(client, code, "extraordinaria").count(EXTRA["message"]) == 1
        )
    for code in untouched:
        assert tasks_named(get_journey(client, code), EXTRA["name"]) == []


def test_mass_send_by_country_and_to_everyone(
    client: TestClient,
    database: psycopg.Connection,
) -> None:
    # Primaria moves to another country, so country and everyone are not the same teachers.
    country_id = client.post(
        "/admin/countries", json={"code": "FI", "name": "Finlandia"}
    ).json()["id"]
    database.execute(
        "UPDATE programa SET pais_id = %(country_id)s WHERE id = 2",
        {"country_id": country_id},
    )
    in_country = len(fetch_codes(database, is_open=True, program_id=2))
    total = find_one(
        database,
        "SELECT count(*) AS n FROM profesor WHERE estado IN ('activa', 'pausada')",
    )["n"]

    by_country = send(client, {"scope": "country", "countryId": country_id})
    everyone = send(client, {"scope": "all"}, name="A todas")

    assert by_country == {"teacherCount": in_country}
    assert everyone == {"teacherCount": total}
    assert 0 < in_country < total
    sends = {item["name"]: item for item in client.get("/admin/extra-tasks").json()}
    assert sends[EXTRA["name"]]["programs"] == ["Finlandia · Primaria"]
    assert sorted(sends["A todas"]["programs"]) == [
        "Finlandia · Primaria",
        "Irlanda · Crèche",
        "Irlanda · Secundaria",
    ]


def test_audience_without_teachers_or_wrong(client: TestClient) -> None:
    country_id = client.post(
        "/admin/countries", json={"code": "FI", "name": "Finlandia"}
    ).json()["id"]

    def post(audience: dict):
        return client.post("/admin/extra-tasks", json=EXTRA | {"audience": audience})

    empty = post({"scope": "country", "countryId": country_id})
    unknown = post({"scope": "program", "programId": 999999})

    assert (empty.status_code, error_codes(empty)) == (409, ["no_open_cases"])
    assert (unknown.status_code, error_codes(unknown)) == (404, ["audience_not_found"])
    for wrong in (
        {"scope": "program"},
        {"scope": "country", "programId": CRECHE_ID},
        {"scope": "all", "programId": CRECHE_ID},
    ):
        assert post(wrong).status_code == 422
        params = client.get("/admin/extra-tasks/audience", params=wrong)
        assert params.status_code == 422
    assert client.get("/admin/extra-tasks").json() == []


def test_undo_hides_it_from_who_had_not_done_it(
    client: TestClient,
    database: psycopg.Connection,
) -> None:
    codes = fetch_codes(database, is_open=True)
    done, rejected, pending = codes[:3]
    before = {code: get_journey(client, code) for code in codes[:3]}
    send(client)
    send(client, name="Otro envío")
    for code in (done, rejected):
        task_id = tasks_named(get_journey(client, code), EXTRA["name"])[0]["id"]
        client.put(f"/teachers/{code}/tasks/{task_id}", json={"isCompleted": True})
    progress_id = tasks_named(get_journey(client, rejected), EXTRA["name"])[0][
        "progressId"
    ]
    client.post(
        f"/admin/validations/{progress_id}",
        json={"decision": "rechazada", "note": "Falta una página"},
    )
    sends = {item["name"]: item for item in client.get("/admin/extra-tasks").json()}
    first = sends[EXTRA["name"]]
    assert (first["teacherCount"], first["doneCount"]) == (len(codes), 1)
    assert first["undoneAt"] is None

    response = client.post(f"/admin/extra-tasks/{first['id']}/undo", json=UNDO)

    assert response.status_code == 200
    assert response.json() == {"teacherCount": len(codes) - 1}
    notice = f"La tarea «{EXTRA['name']}» ya no es necesaria. Motivo: {UNDO['reason']}"
    after = {code: get_journey(client, code) for code in codes[:3]}
    assert [t["isArchived"] for t in tasks_named(after[done], EXTRA["name"])] == [True]
    assert tasks_named(after[rejected], EXTRA["name"]) == []
    assert tasks_named(after[pending], EXTRA["name"]) == []
    assert news_messages(client, done, "archivo").count(notice) == 0
    assert news_messages(client, rejected, "archivo").count(notice) == 1
    assert news_messages(client, pending, "archivo").count(notice) == 1
    for code in codes[:3]:
        assert position(after[code]) == position(before[code])
        assert len(tasks_named(after[code], "Otro envío")) == 1

    listed = {item["name"]: item for item in client.get("/admin/extra-tasks").json()}
    again = client.post(f"/admin/extra-tasks/{first['id']}/undo", json=UNDO)
    assert listed[EXTRA["name"]]["undoneAt"] is not None
    assert listed[EXTRA["name"]]["doneCount"] == 1
    assert listed["Otro envío"]["undoneAt"] is None
    assert (again.status_code, error_codes(again)) == (409, ["already_undone"])


def test_undo_does_not_notify_closed_cases(
    client: TestClient,
    database: psycopg.Connection,
) -> None:
    codes = fetch_codes(database, is_open=True)
    send(client)
    database.execute(
        "UPDATE profesor SET estado = 'abandono' WHERE codigo = %(code)s",
        {"code": codes[0]},
    )
    send_id = client.get("/admin/extra-tasks").json()[0]["id"]

    undone = client.post(f"/admin/extra-tasks/{send_id}/undo", json=UNDO)

    assert undone.json() == {"teacherCount": len(codes) - 1}
    assert tasks_named(get_journey(client, codes[0]), EXTRA["name"]) == []


def test_only_a_send_can_be_undone(
    client: TestClient,
    database: psycopg.Connection,
) -> None:
    code = fetch_codes(database, is_open=True)[0]
    single = client.post(f"/admin/teachers/{code}/extra-tasks", json=EXTRA).json()
    send(client)
    first = client.get("/admin/extra-tasks").json()[0]["id"]

    for task_id in (single["id"], first + 1, 999999):
        response = client.post(f"/admin/extra-tasks/{task_id}/undo", json=UNDO)
        assert (response.status_code, error_codes(response)) == (
            404,
            ["send_not_found"],
        )
    blank = client.post(f"/admin/extra-tasks/{first}/undo", json={"reason": "  "})
    assert blank.status_code == 422


def test_undo_leaves_other_extra_tasks_alone(
    client: TestClient, database: psycopg.Connection
) -> None:
    # A task of the first phase nobody has done, archived and recovered: some get an extra copy.
    task_id = find_one(
        database,
        "SELECT t.id FROM tarea t JOIN fase f ON f.id = t.fase_id "
        "WHERE f.programa_version_id = 1 AND f.orden = 1 AND t.profesor_id IS NULL "
        "AND t.archivado_en IS NULL ORDER BY t.orden LIMIT 1",
    )["id"]
    database.execute("DELETE FROM progreso WHERE tarea_id = %(id)s", {"id": task_id})
    client.post(f"/admin/tasks/{task_id}/archive", json=UNDO)
    client.post(f"/admin/tasks/{task_id}/unarchive")
    code = fetch_codes(database, is_open=True)[0]
    client.post(f"/admin/teachers/{code}/extra-tasks", json=EXTRA | {"name": "Suelta"})
    live_extras = (
        "SELECT array_agg(id ORDER BY id) AS ids, count(origen_id) AS copies FROM tarea "
        "WHERE profesor_id IS NOT NULL AND archivado_en IS NULL"
    )
    before = find_one(database, live_extras)
    send(client)
    send_id = client.get("/admin/extra-tasks").json()[0]["id"]

    client.post(f"/admin/extra-tasks/{send_id}/undo", json=UNDO)

    assert before["copies"] > 0
    assert find_one(database, live_extras) == before


def test_archiving_a_phase_keeps_the_send_together(
    client: TestClient, database: psycopg.Connection
) -> None:
    codes = fetch_codes(database, is_open=True)
    send(client)
    phase_id = get_journey(client, codes[0])["currentPhaseId"]
    client.post(f"/admin/phases/{phase_id}/archive", json=UNDO)
    moved = tasks_named(get_journey(client, codes[0]), EXTRA["name"])
    send_id = client.get("/admin/extra-tasks").json()[0]["id"]

    undone = client.post(f"/admin/extra-tasks/{send_id}/undo", json=UNDO)

    assert len(moved) == 1
    assert undone.json() == {"teacherCount": len(codes)}
    assert tasks_named(get_journey(client, codes[0]), EXTRA["name"]) == []


def test_send_also_reaches_the_teachers_of_a_retired_program(
    client: TestClient, database: psycopg.Connection
) -> None:
    client.post(f"/admin/programs/{CRECHE_ID}/retire")

    assert send(client) == {"teacherCount": len(fetch_codes(database, is_open=True))}
