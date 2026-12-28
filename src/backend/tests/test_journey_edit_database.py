"""Editing, reordering and deleting (/admin, issue #42) against the real database with the seed.

Each test runs in a transaction that is rolled back. They need TEST_DATABASE_URL (see
src/backend/README.md); without it they are skipped.
"""

import os
from collections.abc import Iterator

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

from app.database import get_connection
from app.main import app

FINAL_TASK = {"isMilestone": True, "requiresValidation": True, "isFinal": True}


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


@pytest.fixture
def draft(client: TestClient) -> dict:
    """A draft with two phases: «Papeles» (Pasaporte with a material, DNI) and «Llegada» (Empieza)."""
    country = client.post("/admin/countries", json={"code": "FI", "name": "Finlandia"})
    program = client.post(
        "/admin/programs",
        json={"countryId": country.json()["id"], "name": "Au pair Finlandia"},
    ).json()
    version_id = program["draftVersionId"]
    papers = create_phase(client, version_id, "Papeles", 1)
    arrival = create_phase(client, version_id, "Llegada", 2)
    passport = create_task(client, papers, {"name": "Pasaporte", "order": 1})
    create_task(client, papers, {"name": "DNI", "order": 2})
    create_task(client, arrival, {"name": "Empieza", "order": 1, **FINAL_TASK})
    client.post(
        f"/admin/tasks/{passport}/materials",
        json={"title": "Guía", "type": "pdf", "url": "https://example.com/guia.pdf"},
    )
    return get_tree(client, version_id)


@pytest.fixture
def published(client: TestClient, draft: dict) -> dict:
    assert client.post(f"/admin/versions/{draft['id']}/publish").status_code == 200
    return get_tree(client, draft["id"])


def create_phase(client: TestClient, version_id: int, name: str, order: int) -> int:
    url = f"/admin/versions/{version_id}/phases"
    return client.post(url, json={"name": name, "order": order}).json()["id"]


def create_task(client: TestClient, phase_id: int, task: dict) -> int:
    return client.post(f"/admin/phases/{phase_id}/tasks", json=task).json()["id"]


def get_tree(client: TestClient, version_id: int) -> dict:
    return client.get(f"/admin/versions/{version_id}").json()


def error_code(response) -> str:
    return response.json()["detail"][0]["code"]


def names(items: list[dict]) -> list[str]:
    return [item["name"] for item in items]


# --- Edit ------------------------------------------------------------------------------------


def test_edit_everything_in_a_draft(client: TestClient, draft: dict) -> None:
    phase = draft["phases"][0]
    task = phase["tasks"][0]

    renamed = client.patch(f"/admin/phases/{phase['id']}", json={"name": "Documentos"})
    edited = client.patch(
        f"/admin/tasks/{task['id']}",
        json={"description": "Vigente", "isMandatory": False, "isMilestone": True},
    )

    assert renamed.status_code == edited.status_code == 200
    assert (renamed.json()["name"], len(renamed.json()["tasks"])) == ("Documentos", 2)
    expected = {"description": "Vigente", "isMandatory": False, "isMilestone": True}
    assert edited.json() == {**task, **expected}
    assert get_tree(client, draft["id"])["phases"][0]["tasks"][0] == edited.json()


def test_description_can_be_emptied(client: TestClient, draft: dict) -> None:
    url = f"/admin/tasks/{draft['phases'][0]['tasks'][0]['id']}"
    client.patch(url, json={"description": "Vigente"})

    assert client.patch(url, json={"description": None}).json()["description"] is None


def test_final_task_stays_validated(client: TestClient, draft: dict) -> None:
    final_task = draft["phases"][1]["tasks"][0]
    plain_task = draft["phases"][0]["tasks"][0]

    unvalidated = client.patch(
        f"/admin/tasks/{final_task['id']}", json={"requiresValidation": False}
    )
    promoted = client.patch(f"/admin/tasks/{plain_task['id']}", json={"isFinal": True})
    promoted_whole = client.patch(f"/admin/tasks/{plain_task['id']}", json=FINAL_TASK)

    assert unvalidated.status_code == promoted.status_code == 422
    assert error_code(unvalidated) == "final_task_not_validated"
    assert promoted_whole.status_code == 200


@pytest.mark.parametrize("version_status", ["publicada", "reemplazada"])
def test_published_version_only_changes_its_texts(
    client: TestClient,
    database: psycopg.Connection,
    published: dict,
    version_status: str,
) -> None:
    database.execute(
        "UPDATE programa_version SET estado = %(status)s WHERE id = %(id)s",
        {"status": version_status, "id": published["id"]},
    )
    phase = published["phases"][0]
    task = phase["tasks"][0]
    material = task["materials"][0]
    url = f"/admin/tasks/{task['id']}"

    responses = [
        client.patch(f"/admin/phases/{phase['id']}", json={"name": "Documentos"}),
        client.patch(url, json={"name": "Pasaporte en vigor", "isMandatory": True}),
        client.patch(
            f"/admin/materials/{material['id']}", json={"url": "https://example.com/v2"}
        ),
    ]
    structural = client.patch(url, json={"name": "X", "isMandatory": False})

    assert [response.status_code for response in responses] == [200, 200, 200]
    assert (structural.status_code, error_code(structural)) == (
        409,
        "structural_change_published",
    )
    tree = get_tree(client, published["id"])
    assert tree["phases"][0]["name"] == "Documentos"
    assert tree["phases"][0]["tasks"][0]["name"] == "Pasaporte en vigor"
    assert tree["phases"][0]["tasks"][0]["materials"] == [
        {**material, "url": "https://example.com/v2"}
    ]


def test_correcting_a_material_only_changes_that_version(
    client: TestClient, database: psycopg.Connection
) -> None:
    """The seed's draft was copied from a published version: each one has its own materials."""
    copied_task = database.execute(
        "SELECT id AS copy_id, origen_id AS original_id FROM tarea "
        "WHERE origen_id IS NOT NULL ORDER BY id LIMIT 1"
    ).fetchone()
    assert copied_task is not None, "el seed no tiene tareas copiadas entre versiones"
    copy_material, original_material = (
        database.execute(
            "INSERT INTO material (tarea_id, titulo, tipo, ruta_gcs, subido_por) "
            "VALUES (%(task_id)s, 'Guía', 'pdf', 'https://example.com/v1', 1) RETURNING id",
            {"task_id": copied_task[key]},
        ).fetchone()["id"]
        for key in ("copy_id", "original_id")
    )

    response = client.patch(
        f"/admin/materials/{original_material}", json={"url": "https://example.com/v2"}
    )

    assert response.json()["url"] == "https://example.com/v2"
    copy = database.execute(
        "SELECT ruta_gcs FROM material WHERE id = %(id)s", {"id": copy_material}
    ).fetchone()
    assert copy["ruta_gcs"] == "https://example.com/v1"


def test_edit_country_and_program(client: TestClient, draft: dict) -> None:
    programs = client.get("/admin/programs").json()
    program = next(p for p in programs if p["id"] == draft["programId"])
    country_url = f"/admin/countries/{program['countryId']}"

    inactive = client.patch(country_url, json={"isActive": False})
    same_name = client.patch(country_url, json={"name": "FINLANDIA"})
    renamed = client.patch(f"/admin/programs/{program['id']}", json={"name": "Au pair"})

    assert (inactive.json()["name"], inactive.json()["isActive"]) == (
        "Finlandia",
        False,
    )
    assert (same_name.status_code, same_name.json()["isActive"]) == (200, False)
    assert renamed.json()["name"] == "Au pair"
    assert renamed.json()["versions"] == program["versions"]


def test_repeated_names(client: TestClient, draft: dict) -> None:
    programs = client.get("/admin/programs").json()
    finnish = next(p for p in programs if p["id"] == draft["programId"])
    other = client.post(
        "/admin/programs", json={"countryId": finnish["countryId"], "name": "Primaria"}
    ).json()

    country = client.patch(
        f"/admin/countries/{finnish['countryId']}", json={"name": "irlanda"}
    )
    program = client.patch(
        f"/admin/programs/{other['id']}", json={"name": "AU PAIR FINLANDIA"}
    )
    in_another_country = client.patch(
        f"/admin/programs/{finnish['id']}", json={"name": "Secundaria"}
    )

    assert (country.status_code, error_code(country)) == (409, "country_exists")
    assert (program.status_code, error_code(program)) == (409, "program_exists")
    assert in_another_country.status_code == 200


def test_explicit_null_is_rejected(client: TestClient, draft: dict) -> None:
    task_id = draft["phases"][0]["tasks"][0]["id"]

    response = client.patch(f"/admin/tasks/{task_id}", json={"name": None})

    assert response.status_code == 422


# --- Delete ----------------------------------------------------------------------------------


def test_delete_from_a_draft_takes_what_is_inside(
    client: TestClient, database: psycopg.Connection, draft: dict
) -> None:
    papers, arrival = draft["phases"]
    material = papers["tasks"][0]["materials"][0]

    phase = client.delete(f"/admin/phases/{papers['id']}")
    task = client.delete(f"/admin/tasks/{arrival['tasks'][0]['id']}")

    assert (phase.status_code, phase.content) == (204, b"")
    assert task.status_code == 204
    tree = get_tree(client, draft["id"])
    assert names(tree["phases"]) == ["Llegada"]
    assert tree["phases"][0]["tasks"] == []
    assert client.delete(f"/admin/materials/{material['id']}").status_code == 404


def test_delete_a_material(client: TestClient, draft: dict) -> None:
    material = draft["phases"][0]["tasks"][0]["materials"][0]

    assert client.delete(f"/admin/materials/{material['id']}").status_code == 204
    tree = get_tree(client, draft["id"])
    assert tree["phases"][0]["tasks"][0]["materials"] == []


def test_nothing_is_deleted_or_reordered_once_published(
    client: TestClient, published: dict
) -> None:
    phase = published["phases"][0]
    task = phase["tasks"][0]
    phase_ids = [p["id"] for p in published["phases"]]
    task_ids = [t["id"] for t in phase["tasks"]]

    responses = [
        client.delete(f"/admin/phases/{phase['id']}"),
        client.delete(f"/admin/tasks/{task['id']}"),
        client.delete(f"/admin/materials/{task['materials'][0]['id']}"),
        client.put(
            f"/admin/versions/{published['id']}/phase-order",
            json={"phaseIds": phase_ids[::-1]},
        ),
        client.put(
            f"/admin/phases/{phase['id']}/task-order", json={"taskIds": task_ids[::-1]}
        ),
    ]

    for response in responses:
        assert (response.status_code, error_code(response)) == (
            409,
            "version_not_draft",
        )
    assert "archívalo" in responses[0].json()["detail"][0]["message"]
    assert get_tree(client, published["id"]) == published


# --- Order -----------------------------------------------------------------------------------


def test_reorder_phases_and_tasks(client: TestClient, draft: dict) -> None:
    papers = draft["phases"][0]
    phase_ids = [phase["id"] for phase in draft["phases"]]
    task_ids = [task["id"] for task in papers["tasks"]]

    phases = client.put(
        f"/admin/versions/{draft['id']}/phase-order", json={"phaseIds": phase_ids[::-1]}
    )
    tasks = client.put(
        f"/admin/phases/{papers['id']}/task-order", json={"taskIds": task_ids[::-1]}
    )

    assert phases.status_code == tasks.status_code == 200
    assert names(phases.json()["phases"]) == ["Llegada", "Papeles"]
    tree = tasks.json()
    assert [phase["order"] for phase in tree["phases"]] == [1, 2]
    assert names(tree["phases"][1]["tasks"]) == ["DNI", "Pasaporte"]
    assert [task["order"] for task in tree["phases"][1]["tasks"]] == [1, 2]


def test_reorder_leaves_archived_and_extra_tasks_alone(
    client: TestClient, database: psycopg.Connection, draft: dict
) -> None:
    papers = draft["phases"][0]
    passport, dni = (task["id"] for task in papers["tasks"])
    database.execute(
        "UPDATE tarea SET archivado_en = now(), motivo_archivo = 'test' WHERE id = %(id)s",
        {"id": passport},
    )
    extra = database.execute(
        "INSERT INTO tarea (fase_id, nombre, orden, profesor_id) "
        "VALUES (%(id)s, 'Extra', 7, (SELECT min(id) FROM profesor)) RETURNING id",
        {"id": papers["id"]},
    ).fetchone()["id"]
    url = f"/admin/phases/{papers['id']}/task-order"

    with_archived = client.put(url, json={"taskIds": [dni, passport]})
    only_live = client.put(url, json={"taskIds": [dni]})

    assert error_code(with_archived) == "order_mismatch"
    assert only_live.status_code == 200
    assert only_live.json()["phases"][0]["tasks"][0]["id"] == dni
    extra_order = database.execute(
        "SELECT orden FROM tarea WHERE id = %(id)s", {"id": extra}
    ).fetchone()["orden"]
    assert extra_order == 7


def test_reorder_needs_every_item_once(client: TestClient, draft: dict) -> None:
    first, second = (phase["id"] for phase in draft["phases"])
    foreign_task = draft["phases"][1]["tasks"][0]["id"]
    papers = draft["phases"][0]
    phase_url = f"/admin/versions/{draft['id']}/phase-order"
    task_url = f"/admin/phases/{papers['id']}/task-order"
    task_ids = [task["id"] for task in papers["tasks"]]

    responses = [
        client.put(phase_url, json={"phaseIds": [first]}),
        client.put(phase_url, json={"phaseIds": [first, second, second]}),
        client.put(phase_url, json={"phaseIds": [first, first]}),
        client.put(task_url, json={"taskIds": [*task_ids, foreign_task]}),
    ]

    for response in responses:
        assert (response.status_code, error_code(response)) == (409, "order_mismatch")
    assert get_tree(client, draft["id"]) == draft


# --- What does not exist ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("PATCH", "/admin/countries/999999", {"name": "X"}),
        ("PATCH", "/admin/programs/999999", {"name": "X"}),
        ("PATCH", "/admin/phases/999999", {"name": "X"}),
        ("PATCH", "/admin/tasks/999999", {"name": "X"}),
        ("PATCH", "/admin/materials/999999", {"title": "X"}),
        ("DELETE", "/admin/phases/999999", None),
        ("DELETE", "/admin/tasks/999999", None),
        ("DELETE", "/admin/materials/999999", None),
        ("PUT", "/admin/versions/999999/phase-order", {"phaseIds": []}),
        ("PUT", "/admin/phases/999999/task-order", {"taskIds": []}),
    ],
)
def test_unknown_resources_return_404(
    client: TestClient, method: str, path: str, body: dict | None
) -> None:
    response = client.request(method, path, json=body)

    assert response.status_code == 404
    assert response.json()["detail"][0]["message"] == "No encontrado."


def test_archived_and_extra_tasks_do_not_exist_here(
    client: TestClient, database: psycopg.Connection, draft: dict
) -> None:
    papers, arrival = draft["phases"]
    passport, dni = papers["tasks"]
    material_id = passport["materials"][0]["id"]
    database.execute(
        "UPDATE tarea SET archivado_en = now(), motivo_archivo = 'test' WHERE id = %(id)s",
        {"id": passport["id"]},
    )
    database.execute(
        "UPDATE tarea SET profesor_id = (SELECT min(id) FROM profesor) WHERE id = %(id)s",
        {"id": dni["id"]},
    )
    database.execute(
        "UPDATE fase SET archivado_en = now(), motivo_archivo = 'test' WHERE id = %(id)s",
        {"id": arrival["id"]},
    )

    for path in (
        f"/admin/tasks/{passport['id']}",
        f"/admin/tasks/{dni['id']}",
        f"/admin/tasks/{arrival['tasks'][0]['id']}",
        f"/admin/phases/{arrival['id']}",
        f"/admin/materials/{material_id}",
    ):
        assert client.patch(path, json={}).status_code == 404
        assert client.delete(path).status_code == 404
