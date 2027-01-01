"""Archiving, unarchiving, new materials and news (issue #42) against the real database with the seed.

They need TEST_DATABASE_URL (see src/backend/README.md); without it they are skipped.
"""

import psycopg
import pytest
from fastapi.testclient import TestClient

REASON = {"reason": "Ya no lo piden"}
LINK = {"title": "Guía nueva", "type": "pdf", "url": "https://example.com/guia.pdf"}
OPEN = ("activa", "pausada")
DONE = ("completada", "validada")
CRECHE, PRIMARIA, SECUNDARIA = 1, 2, 3
every_phase = pytest.mark.parametrize(
    ("version_id", "order"),
    [(v, o) for v in (CRECHE, PRIMARIA, SECUNDARIA) for o in (1, 2, 3)],
)


def find_one(database: psycopg.Connection, query: str, **params) -> dict:
    row = database.execute(query, params).fetchone()
    assert row is not None, "el seed no tiene datos para este test"
    return row


def error_codes(response) -> list[str]:
    return [problem["code"] for problem in response.json()["detail"]]


def post(client: TestClient, path: str, body: dict | None = None) -> dict:
    response = client.post(path, json=body)
    assert response.status_code in (200, 201), response.text
    return response.json()


def read_journey(client: TestClient, code: str) -> dict:
    return client.get(f"/teachers/{code}/journey").json()


def read_open_journeys(
    client: TestClient, database: psycopg.Connection, version_id: int
) -> dict[str, dict]:
    rows = database.execute(
        "SELECT codigo FROM profesor WHERE programa_version_id = %(v)s "
        "AND estado IN ('activa', 'pausada') ORDER BY id",
        {"v": version_id},
    ).fetchall()
    return {row["codigo"]: read_journey(client, row["codigo"]) for row in rows}


def current_order(journey: dict) -> int | None:
    return next(
        (p["order"] for p in journey["phases"] if p["state"] == "current"), None
    )


def tasks_of(journey: dict) -> list[dict]:
    return [task for phase in journey["phases"] for task in phase["tasks"]]


def extra_ids(journey: dict) -> set[int]:
    return {task["id"] for task in tasks_of(journey) if task["isExtra"]}


def position(journey: dict) -> tuple:
    return (
        journey["currentPhaseId"],
        journey["daysInCurrentPhase"],
        journey["progressPercent"],
    )


def find_phase(database: psycopg.Connection, version_id: int, order: int) -> int:
    query = "SELECT id FROM fase WHERE programa_version_id = %(v)s AND orden = %(o)s"
    return find_one(database, query, v=version_id, o=order)["id"]


def find_final(database: psycopg.Connection, version_id: int) -> dict:
    query = (
        "SELECT t.id, t.fase_id AS phase_id FROM tarea t JOIN fase f ON f.id = t.fase_id "
        "WHERE f.programa_version_id = %(v)s AND t.es_final"
    )
    return find_one(database, query, v=version_id)


def free_final_candidate(database: psycopg.Connection, version_id: int) -> None:
    """El seed de la demo tiene una profe en cada fase: sin esto, ninguna tarea puede ser la nueva final."""
    database.execute(
        "DELETE FROM progreso WHERE tarea_id = (SELECT t.id FROM tarea t "
        "JOIN fase f ON f.id = t.fase_id WHERE f.programa_version_id = %(v)s "
        "AND t.profesor_id IS NULL AND t.es_hito AND t.obligatoria "
        "AND t.requiere_validacion AND NOT t.es_final "
        "ORDER BY f.orden DESC, t.orden DESC LIMIT 1)",
        {"v": version_id},
    )


def in_phase(journeys: dict[str, dict], order: int) -> list[str]:
    codes = [code for code, j in journeys.items() if current_order(j) == order]
    assert codes, "el seed no tiene profes en esa fase"
    return codes


def add_required_task(
    database: psycopg.Connection, phase_id: int, name: str = "Trámite nuevo"
) -> int:
    """A task nobody has done, so every teacher at or before this phase has it pending."""
    return find_one(
        database,
        "INSERT INTO tarea (fase_id, nombre, orden, requiere_validacion) "
        "VALUES (%(f)s, %(n)s, 90, true) RETURNING id",
        f=phase_id,
        n=name,
    )["id"]


def teacher_past_an_archived_task(
    client: TestClient, database: psycopg.Connection
) -> tuple[str, int]:
    """A teacher whose only pending task in phase 1 gets archived, so she moves on to phase 2."""
    phase_id = find_phase(database, SECUNDARIA, 1)
    code = in_phase(read_open_journeys(client, database, SECUNDARIA), 2)[0]
    task_id = add_required_task(database, phase_id)
    post(client, f"/admin/tasks/{task_id}/materials", LINK)
    assert current_order(read_journey(client, code)) == 1
    post(client, f"/admin/tasks/{task_id}/archive", REASON)
    assert current_order(read_journey(client, code)) == 2
    return code, task_id


# --- Archiving -----------------------------------------------------------------------------


@every_phase
def test_archiving_a_phase_only_moves_the_teachers_who_were_in_it(
    client: TestClient, database: psycopg.Connection, version_id: int, order: int
) -> None:
    phase_id = find_phase(database, version_id, order)
    before = read_open_journeys(client, database, version_id)

    post(client, f"/admin/phases/{phase_id}/archive", REASON)

    for code, new in read_open_journeys(client, database, version_id).items():
        old = before[code]
        assert extra_ids(new) == extra_ids(old)
        if current_order(old) == order:
            assert current_order(new) > order
            assert (
                new["daysInCurrentPhase"] <= 1
            )  # Python and Postgres may differ at midnight
        else:
            assert current_order(new) == current_order(old)
            assert new["daysInCurrentPhase"] == old["daysInCurrentPhase"]


@every_phase
def test_archived_phase_only_shows_what_she_had_done(
    client: TestClient, database: psycopg.Connection, version_id: int, order: int
) -> None:
    phase_id = find_phase(database, version_id, order)
    before = read_open_journeys(client, database, version_id)

    post(client, f"/admin/phases/{phase_id}/archive", REASON)

    def tasks_in_phase(journey: dict) -> list[dict]:
        return [t for p in journey["phases"] if p["id"] == phase_id for t in p["tasks"]]

    for code, new in read_open_journeys(client, database, version_id).items():
        done = [
            t["id"] for t in tasks_in_phase(before[code]) if t["progressStatus"] in DONE
        ]
        assert [t["id"] for t in tasks_in_phase(new)] == done


def test_archiving_notifies_only_open_cases_with_something_pending(
    client: TestClient, database: psycopg.Connection
) -> None:
    phase_id = find_phase(database, PRIMARIA, 2)
    journeys = read_open_journeys(client, database, PRIMARIA)
    pending = {code for code, j in journeys.items() if current_order(j) <= 2}

    result = post(client, f"/admin/phases/{phase_id}/archive", REASON)

    rows = database.execute(
        "SELECT p.codigo, n.mensaje FROM novedad n JOIN profesor p ON p.id = n.profesor_id "
        "WHERE n.fase_id = %(f)s AND n.tipo = 'archivo'",
        {"f": phase_id},
    ).fetchall()
    assert {row["codigo"] for row in rows} == pending
    assert result["notifiedTeachers"] == len(rows) == len(pending)
    assert all(REASON["reason"] in row["mensaje"] for row in rows)
    archived = next(p for p in result["version"]["phases"] if p["id"] == phase_id)
    assert archived["archivedAt"] is not None
    assert archived["archiveReason"] == REASON["reason"]


def test_archiving_a_task_waiting_for_validation_takes_it_out_of_the_queue(
    client: TestClient, database: psycopg.Connection
) -> None:
    phase_id = find_phase(database, SECUNDARIA, 1)
    code = in_phase(read_open_journeys(client, database, SECUNDARIA), 2)[0]
    task_id = add_required_task(database, phase_id)
    client.put(f"/teachers/{code}/tasks/{task_id}", json={"isCompleted": True})
    progress_id = next(
        t["progressId"]
        for t in tasks_of(read_journey(client, code))
        if t["id"] == task_id
    )

    def queue() -> list[int]:
        return [p["progressId"] for p in client.get("/admin/validations").json()]

    assert progress_id in queue()

    post(client, f"/admin/tasks/{task_id}/archive", REASON)
    review = client.post(
        f"/admin/validations/{progress_id}", json={"decision": "validada"}
    )

    assert progress_id not in queue()
    assert review.status_code == 409
    assert error_codes(review) == ["task_archived"]
    assert task_id in [t["id"] for t in tasks_of(read_journey(client, code))]


def test_a_rejected_task_disappears_when_archived(
    client: TestClient, database: psycopg.Connection
) -> None:
    code = in_phase(read_open_journeys(client, database, SECUNDARIA), 2)[0]
    task_id = add_required_task(database, find_phase(database, SECUNDARIA, 1))
    database.execute(
        "INSERT INTO progreso (profesor_id, tarea_id, estado, fecha_real, validada_por, validada_en) "
        "SELECT id, %(t)s, 'rechazada', current_date, 1, now() FROM profesor WHERE codigo = %(c)s",
        {"t": task_id, "c": code},
    )
    assert task_id in [t["id"] for t in tasks_of(read_journey(client, code))]

    post(client, f"/admin/tasks/{task_id}/archive", REASON)

    assert task_id not in [t["id"] for t in tasks_of(read_journey(client, code))]


def test_what_cannot_be_archived(
    client: TestClient, database: psycopg.Connection
) -> None:
    draft = find_one(
        database,
        "SELECT f.id AS phase_id, t.id AS task_id FROM programa_version v "
        "JOIN fase f ON f.programa_version_id = v.id JOIN tarea t ON t.fase_id = f.id "
        "WHERE v.estado = 'borrador' LIMIT 1",
    )
    phase_id = find_phase(database, SECUNDARIA, 1)
    tasks = database.execute(
        "SELECT id FROM tarea WHERE fase_id = %(f)s AND profesor_id IS NULL "
        "AND archivado_en IS NULL ORDER BY orden",
        {"f": phase_id},
    ).fetchall()
    for task in tasks[1:]:
        post(client, f"/admin/tasks/{task['id']}/archive", REASON)

    def archive_errors(path: str) -> list[str]:
        return error_codes(client.post(f"/admin/{path}/archive", json=REASON))

    assert archive_errors(f"phases/{draft['phase_id']}") == ["version_is_draft"]
    assert archive_errors(f"tasks/{draft['task_id']}") == ["version_is_draft"]
    assert archive_errors(f"tasks/{tasks[0]['id']}") == ["last_task_in_phase"]
    assert archive_errors(f"tasks/{tasks[1]['id']}") == ["already_archived"]
    assert archive_errors("phases/999999") == ["phase_not_found"]
    not_archived = client.post(f"/admin/phases/{phase_id}/unarchive")
    assert error_codes(not_archived) == ["not_archived"]
    no_reason = client.post(f"/admin/phases/{phase_id}/archive", json={"reason": "  "})
    assert no_reason.status_code == 422


# --- Final task ------------------------------------------------------------------------------


def test_archiving_the_final_task_needs_a_valid_new_one(
    client: TestClient, database: psycopg.Connection
) -> None:
    final = find_final(database, PRIMARIA)
    free_final_candidate(database, PRIMARIA)
    candidates = client.get(f"/admin/versions/{PRIMARIA}/final-task-candidates").json()
    task_url = f"/admin/tasks/{final['id']}/archive"
    phase_url = f"/admin/phases/{final['phase_id']}/archive"
    done_task = find_one(
        database,
        "SELECT g.tarea_id AS id FROM progreso g JOIN tarea t ON t.id = g.tarea_id "
        "JOIN profesor p ON p.id = g.profesor_id "
        "WHERE p.programa_version_id = %(v)s AND p.estado = 'activa' LIMIT 1",
        v=PRIMARIA,
    )["id"]

    for url in (task_url, phase_url):
        assert error_codes(client.post(url, json=REASON)) == ["new_final_task_required"]
    invalid = client.post(task_url, json=REASON | {"newFinalTaskId": done_task})
    assert error_codes(invalid) == ["invalid_final_task"]

    new_final_id = candidates[0]["id"]
    tree = post(client, task_url, REASON | {"newFinalTaskId": new_final_id})["version"]
    assert [t["id"] for t in tasks_of(tree) if t["isFinal"]] == [new_final_id]


def test_a_new_final_task_does_not_reopen_the_journey_of_who_already_works(
    client: TestClient, database: psycopg.Connection
) -> None:
    final = find_final(database, PRIMARIA)
    free_final_candidate(database, PRIMARIA)
    codes = [
        row["codigo"]
        for row in database.execute(
            "SELECT codigo FROM profesor WHERE programa_version_id = %(v)s AND estado = 'trabajando'",
            {"v": PRIMARIA},
        )
    ]
    before = {code: position(read_journey(client, code)) for code in codes}
    assert codes
    candidate = client.get(f"/admin/versions/{PRIMARIA}/final-task-candidates").json()[
        0
    ]
    # Nobody has done the new final task, working teachers included.
    database.execute(
        "DELETE FROM progreso WHERE tarea_id = %(t)s", {"t": candidate["id"]}
    )

    body = REASON | {"newFinalTaskId": candidate["id"]}
    post(client, f"/admin/tasks/{final['id']}/archive", body)

    for code in codes:
        assert position(read_journey(client, code))[0] == before[code][0]


# --- Unarchiving -----------------------------------------------------------------------------


@every_phase
def test_unarchiving_a_phase_sends_nobody_back(
    client: TestClient, database: psycopg.Connection, version_id: int, order: int
) -> None:
    phase_id = find_phase(database, version_id, order)
    before = read_open_journeys(client, database, version_id)
    post(client, f"/admin/phases/{phase_id}/archive", REASON)
    archived = read_open_journeys(client, database, version_id)

    post(client, f"/admin/phases/{phase_id}/unarchive")

    for code, final in read_open_journeys(client, database, version_id).items():
        if current_order(archived[code]) > order:
            assert current_order(final) == current_order(archived[code])
            assert final["daysInCurrentPhase"] == archived[code]["daysInCurrentPhase"]
            assert final["progressPercent"] >= before[code]["progressPercent"]
        else:
            assert position(final) == position(before[code])


def test_unarchived_task_reaches_who_went_past_it_as_an_extra_with_its_materials(
    client: TestClient, database: psycopg.Connection
) -> None:
    code, task_id = teacher_past_an_archived_task(client, database)
    archived = read_journey(client, code)

    post(client, f"/admin/tasks/{task_id}/unarchive")

    journey = read_journey(client, code)
    assert position(journey) == position(archived)
    new_ids = extra_ids(journey) - extra_ids(archived)
    copy = next(task for task in tasks_of(journey) if task["id"] in new_ids)
    assert len(new_ids) == 1
    assert copy["name"] == "Trámite nuevo"
    assert [m["title"] for m in copy["materials"]] == [LINK["title"]]
    assert task_id not in [task["id"] for task in tasks_of(journey)]
    news = client.get(f"/teachers/{code}/news").json()
    assert "alta" in [n["type"] for n in news if n["taskName"] == "Trámite nuevo"]


def test_archiving_and_unarchiving_again_reuses_her_copy(
    client: TestClient, database: psycopg.Connection
) -> None:
    code, task_id = teacher_past_an_archived_task(client, database)
    post(client, f"/admin/tasks/{task_id}/unarchive")
    once = read_journey(client, code)

    post(client, f"/admin/tasks/{task_id}/archive", REASON)
    assert extra_ids(read_journey(client, code)) < extra_ids(once)
    post(client, f"/admin/tasks/{task_id}/unarchive")

    assert extra_ids(read_journey(client, code)) == extra_ids(once)


def test_who_already_did_her_copy_is_left_alone(
    client: TestClient, database: psycopg.Connection
) -> None:
    code, task_id = teacher_past_an_archived_task(client, database)
    before = extra_ids(read_journey(client, code))
    post(client, f"/admin/tasks/{task_id}/unarchive")
    copy_id = (extra_ids(read_journey(client, code)) - before).pop()
    client.put(f"/teachers/{code}/tasks/{copy_id}", json={"isCompleted": True})
    news = client.get(f"/teachers/{code}/news").json()
    journey = read_journey(client, code)

    post(client, f"/admin/tasks/{task_id}/archive", REASON)
    post(client, f"/admin/tasks/{task_id}/unarchive")

    assert client.get(f"/teachers/{code}/news").json() == news
    assert read_journey(client, code) == journey


def test_recovered_optional_task_leaves_alone_who_went_past_it(
    client: TestClient, database: psycopg.Connection
) -> None:
    code, task_id = teacher_past_an_archived_task(client, database)
    database.execute(
        "UPDATE tarea SET obligatoria = false WHERE id = %(t)s", {"t": task_id}
    )
    before = read_journey(client, code)
    news = client.get(f"/teachers/{code}/news").json()

    post(client, f"/admin/tasks/{task_id}/unarchive")

    after = read_journey(client, code)
    assert extra_ids(after) == extra_ids(before)
    assert position(after) == position(before)
    assert client.get(f"/teachers/{code}/news").json() == news


def test_recovered_work_changes_nothing_for_who_already_works(
    client: TestClient, database: psycopg.Connection
) -> None:
    _, task_id = teacher_past_an_archived_task(client, database)
    code = find_one(
        database,
        "SELECT codigo AS code FROM profesor "
        "WHERE programa_version_id = %(v)s AND estado = 'trabajando' LIMIT 1",
        v=SECUNDARIA,
    )["code"]
    before = read_journey(client, code)

    post(client, f"/admin/tasks/{task_id}/unarchive")

    assert before["currentPhaseId"] is None
    assert before["progressPercent"] == 100
    assert read_journey(client, code) == before


# --- Before saving, and who validates --------------------------------------------------------


@pytest.mark.parametrize("kind", ["phases", "tasks"])
def test_impact_says_who_will_be_notified(
    client: TestClient, database: psycopg.Connection, kind: str
) -> None:
    phase_id = find_phase(database, SECUNDARIA, 2)
    item_id = phase_id if kind == "phases" else add_required_task(database, phase_id)
    impact = client.get(f"/admin/{kind}/{item_id}/impact").json()

    result = post(client, f"/admin/{kind}/{item_id}/archive", REASON)

    assert impact["pendingTeachers"] == result["notifiedTeachers"] > 0


@pytest.mark.parametrize("kind", ["phases", "tasks"])
def test_recovery_impact_says_who_gets_it_and_who_as_an_extra(
    client: TestClient, database: psycopg.Connection, kind: str
) -> None:
    if kind == "phases":
        item_id = find_phase(database, SECUNDARIA, 2)
        post(client, f"/admin/phases/{item_id}/archive", REASON)
    else:
        _, item_id = teacher_past_an_archived_task(client, database)
    before = read_open_journeys(client, database, SECUNDARIA)

    impact = client.get(f"/admin/{kind}/{item_id}/recovery-impact").json()
    assert read_open_journeys(client, database, SECUNDARIA) == before
    result = post(client, f"/admin/{kind}/{item_id}/unarchive")

    after = read_open_journeys(client, database, SECUNDARIA)
    with_extras = [c for c in after if extra_ids(after[c]) > extra_ids(before[c])]
    assert impact["pendingTeachers"] == result["notifiedTeachers"] > 0
    assert impact["extraTeachers"] == len(with_extras) > 0
    again = client.get(f"/admin/{kind}/{item_id}/recovery-impact")
    assert error_codes(again) == ["not_archived"]


def test_validation_can_change_in_a_published_version_without_losing_progress(
    client: TestClient, database: psycopg.Connection
) -> None:
    task_id = add_required_task(database, find_phase(database, SECUNDARIA, 1))
    code = in_phase(read_open_journeys(client, database, SECUNDARIA), 1)[0]
    client.put(f"/teachers/{code}/tasks/{task_id}", json={"isCompleted": True})
    before = position(read_journey(client, code))
    url = f"/admin/tasks/{task_id}"

    def is_queued() -> bool:
        queue = client.get("/admin/validations").json()
        return (code, "Trámite nuevo") in [
            (item["teacherCode"], item["taskName"]) for item in queue
        ]

    assert client.get(f"{url}/impact").json()["completedTeachers"] == 1
    for requires_validation in (False, True):
        response = client.patch(url, json={"requiresValidation": requires_validation})
        assert response.json()["requiresValidation"] is requires_validation
        assert is_queued() is requires_validation
        assert position(read_journey(client, code)) == before


def test_the_final_task_is_always_validated(
    client: TestClient, database: psycopg.Connection
) -> None:
    final = find_final(database, SECUNDARIA)

    response = client.patch(
        f"/admin/tasks/{final['id']}", json={"requiresValidation": False}
    )

    assert (response.status_code, error_codes(response)) == (
        422,
        ["final_task_not_validated"],
    )


# --- Materials -------------------------------------------------------------------------------


def test_new_material_in_a_published_version_notifies_who_has_not_done_the_task(
    client: TestClient, database: psycopg.Connection
) -> None:
    task_id = add_required_task(database, find_phase(database, SECUNDARIA, 1))
    done, pending = in_phase(read_open_journeys(client, database, SECUNDARIA), 1)[:2]
    client.put(f"/teachers/{done}/tasks/{task_id}", json={"isCompleted": True})

    post(client, f"/admin/tasks/{task_id}/materials", LINK)

    def messages(code: str) -> list[str]:
        news = client.get(f"/teachers/{code}/news").json()
        return [n["message"] for n in news if n["type"] == "alta"]

    assert messages(pending) == ["Hay un material nuevo en «Trámite nuevo»."]
    assert messages(done) == []


def test_archived_material_is_hidden_without_news_and_comes_back_with_it(
    client: TestClient, database: psycopg.Connection
) -> None:
    task_id = add_required_task(database, find_phase(database, SECUNDARIA, 1))
    done, code = in_phase(read_open_journeys(client, database, SECUNDARIA), 1)[:2]
    client.put(f"/teachers/{done}/tasks/{task_id}", json={"isCompleted": True})
    material_id = post(client, f"/admin/tasks/{task_id}/materials", LINK)["id"]
    url = f"/admin/materials/{material_id}"
    news = client.get(f"/teachers/{code}/news").json()
    news_of_done = client.get(f"/teachers/{done}/news").json()

    def titles() -> list[str]:
        task = next(
            t for t in tasks_of(read_journey(client, code)) if t["id"] == task_id
        )
        return [material["title"] for material in task["materials"]]

    result = post(client, f"{url}/archive", REASON)
    task = next(t for t in tasks_of(result["version"]) if t["id"] == task_id)
    assert task["materials"][0]["archiveReason"] == REASON["reason"]
    assert result["notifiedTeachers"] == 0
    assert titles() == []
    again = client.post(f"{url}/archive", json=REASON)
    assert error_codes(again) == ["already_archived"]
    assert client.get(f"/teachers/{code}/news").json() == news

    result = post(client, f"{url}/unarchive")
    assert titles() == [LINK["title"]]
    assert error_codes(client.post(f"{url}/unarchive")) == ["not_archived"]
    latest, *older = client.get(f"/teachers/{code}/news").json()
    assert older == news
    assert (latest["type"], latest["message"]) == (
        "alta",
        f"El material «{LINK['title']}» de «Trámite nuevo» vuelve a estar disponible.",
    )
    assert client.get(f"/teachers/{done}/news").json() == news_of_done
    told = find_one(
        database,
        "SELECT count(*) AS total FROM novedad WHERE tarea_id = %(t)s "
        "AND mensaje LIKE '%%vuelve a estar disponible.'",
        t=task_id,
    )
    assert result["notifiedTeachers"] == told["total"] > 0


def test_material_changes_reach_the_extra_copies(
    client: TestClient, database: psycopg.Connection
) -> None:
    code, task_id = teacher_past_an_archived_task(client, database)
    post(client, f"/admin/tasks/{task_id}/unarchive")

    def titles() -> list[str]:
        journey = read_journey(client, code)
        copy = next(t for t in tasks_of(journey) if t["name"] == "Trámite nuevo")
        return [material["title"] for material in copy["materials"]]

    added = post(client, f"/admin/tasks/{task_id}/materials", LINK | {"title": "Vídeo"})
    assert titles() == [LINK["title"], "Vídeo"]
    post(client, f"/admin/materials/{added['id']}/archive", REASON)
    assert titles() == [LINK["title"]]


def test_unarchived_material_reaches_the_copies_made_while_it_was_archived(
    client: TestClient, database: psycopg.Connection
) -> None:
    code, task_id = teacher_past_an_archived_task(client, database)
    material_id = find_one(
        database,
        "UPDATE material SET archivado_en = now(), motivo_archivo = 'Antigua' "
        "WHERE tarea_id = %(t)s RETURNING id",
        t=task_id,
    )["id"]
    post(client, f"/admin/tasks/{task_id}/unarchive")

    def titles() -> list[str]:
        journey = read_journey(client, code)
        copy = next(
            t
            for t in tasks_of(journey)
            if t["isExtra"] and t["name"] == "Trámite nuevo"
        )
        return [material["title"] for material in copy["materials"]]

    assert titles() == []
    post(client, f"/admin/materials/{material_id}/unarchive")
    assert titles() == [LINK["title"]]

    post(client, f"/admin/materials/{material_id}/archive", REASON)
    assert titles() == []
    post(client, f"/admin/materials/{material_id}/unarchive")
    assert titles() == [LINK["title"]]


def test_material_of_a_draft_is_not_archived(
    client: TestClient, database: psycopg.Connection
) -> None:
    task_id = find_one(
        database,
        "SELECT t.id FROM tarea t JOIN fase f ON f.id = t.fase_id "
        "JOIN programa_version v ON v.id = f.programa_version_id "
        "WHERE v.estado = 'borrador' LIMIT 1",
    )["id"]
    news_count = "SELECT count(*) AS total FROM novedad"
    before = find_one(database, news_count)

    material_id = post(client, f"/admin/tasks/{task_id}/materials", LINK)["id"]
    response = client.post(f"/admin/materials/{material_id}/archive", json=REASON)

    assert error_codes(response) == ["version_is_draft"]
    assert find_one(database, news_count) == before


# --- News ------------------------------------------------------------------------------------


def test_news_are_read_once_and_kept(
    client: TestClient, database: psycopg.Connection
) -> None:
    unread = find_one(
        database,
        "SELECT n.id, p.codigo AS code FROM novedad n JOIN profesor p ON p.id = n.profesor_id "
        "WHERE n.leida_en IS NULL ORDER BY n.id LIMIT 1",
    )
    url = f"/teachers/{unread['code']}/news"

    def read_at() -> str | None:
        news = client.get(url, params={"include": "read"}).json()
        return next(n["readAt"] for n in news if n["id"] == unread["id"])

    assert unread["id"] in [n["id"] for n in client.get(url).json()]
    assert client.post(f"{url}/{unread['id']}/read").status_code == 204
    database.execute(
        "UPDATE novedad SET leida_en = '2026-12-20T10:00:00Z' WHERE id = %(id)s", unread
    )
    first_read_at = read_at()
    assert client.post(f"{url}/{unread['id']}/read").status_code == 204
    assert read_at() == first_read_at
    assert unread["id"] not in [n["id"] for n in client.get(url).json()]


def test_she_cannot_read_the_news_of_another_teacher(
    client: TestClient, database: psycopg.Connection
) -> None:
    other = find_one(
        database,
        "SELECT n.id, (SELECT codigo FROM profesor WHERE id <> n.profesor_id LIMIT 1) AS code "
        "FROM novedad n LIMIT 1",
    )

    response = client.post(f"/teachers/{other['code']}/news/{other['id']}/read")

    assert response.status_code == 404
    assert error_codes(response) == ["news_not_found"]
