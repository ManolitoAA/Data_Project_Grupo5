"""Journey configuration (/admin, issue #42) against the real database with the seed.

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

# The seed has a draft (v2) next to the published v1 of one program.
DRAFT_NEXT_TO_PUBLISHED = """
SELECT d.id AS draft_id, p.id AS published_id
FROM programa_version d
JOIN programa_version p ON p.programa_id = d.programa_id AND p.estado = 'publicada'
WHERE d.estado = 'borrador'
ORDER BY d.id
LIMIT 1
"""

PUBLISHED_VERSION = (
    "SELECT id FROM programa_version WHERE estado = 'publicada' ORDER BY id LIMIT 1"
)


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


def error_codes(response) -> list[str]:
    return [problem["code"] for problem in response.json()["detail"]]


def create_finland_program(client: TestClient) -> dict:
    country = client.post("/admin/countries", json={"code": "fi", "name": "Finlandia"})
    assert country.status_code == 201
    program = client.post(
        "/admin/programs",
        json={"countryId": country.json()["id"], "name": "Au pair Finlandia"},
    )
    assert program.status_code == 201
    return program.json()


def test_sonia_creates_and_publishes_a_new_program(client: TestClient) -> None:
    program = create_finland_program(client)
    version_id = program["draftVersionId"]
    assert program["countryName"] == "Finlandia"
    assert program["publishedVersionId"] is None
    assert [(v["number"], v["status"]) for v in program["versions"]] == [
        (1, "borrador")
    ]

    draft = client.get(f"/admin/versions/{version_id}").json()
    assert draft["phases"] == []
    assert [issue["code"] for issue in draft["publishIssues"]] == ["no_phases"]

    phase = client.post(
        f"/admin/versions/{version_id}/phases", json={"name": "Preparación", "order": 1}
    ).json()
    task = client.post(
        f"/admin/phases/{phase['id']}/tasks",
        json={
            "name": "Empieza a trabajar",
            "order": 1,
            "isMilestone": True,
            "requiresValidation": True,
            "isFinal": True,
        },
    )
    assert task.status_code == 201
    assert task.json()["isNew"] is False
    material = client.post(
        f"/admin/tasks/{task.json()['id']}/materials",
        json={
            "title": "Guía de llegada",
            "type": "pdf",
            "url": "https://example.com/guia.pdf",
        },
    )
    assert material.status_code == 201

    tree = client.get(f"/admin/versions/{version_id}").json()
    assert tree["publishIssues"] == []
    assert tree["phases"][0]["tasks"][0]["materials"][0]["title"] == "Guía de llegada"

    published = client.post(f"/admin/versions/{version_id}/publish")
    assert published.status_code == 200
    assert published.json()["status"] == "publicada"
    assert published.json()["publishedAt"] is not None

    listed = client.get(
        "/admin/programs", params={"countryId": program["countryId"]}
    ).json()
    assert [
        (p["name"], p["publishedVersionId"], p["draftVersionId"]) for p in listed
    ] == [("Au pair Finlandia", version_id, None)]
    assert listed[0]["versions"][0]["phaseCount"] == 1
    assert listed[0]["versions"][0]["taskCount"] == 1


def test_publishing_replaces_the_previous_version(
    client: TestClient, database: psycopg.Connection
) -> None:
    versions = find_one(database, DRAFT_NEXT_TO_PUBLISHED)

    response = client.post(f"/admin/versions/{versions['draft_id']}/publish")

    assert response.status_code == 200
    statuses = {v["id"]: v["status"] for v in response.json()["versions"]}
    assert statuses[versions["draft_id"]] == "publicada"
    assert statuses[versions["published_id"]] == "reemplazada"


def test_draft_tree_marks_tasks_not_copied_from_the_previous_version(
    client: TestClient, database: psycopg.Connection
) -> None:
    draft_id = find_one(database, DRAFT_NEXT_TO_PUBLISHED)["draft_id"]

    tree = client.get(f"/admin/versions/{draft_id}").json()

    tasks = [task for phase in tree["phases"] for task in phase["tasks"]]
    assert tree["number"] > 1
    assert any(task["isNew"] for task in tasks)
    assert not all(task["isNew"] for task in tasks)


def test_publish_reports_every_problem_at_once(client: TestClient) -> None:
    version_id = create_finland_program(client)["draftVersionId"]
    for order in (1, 2):
        client.post(
            f"/admin/versions/{version_id}/phases",
            json={"name": f"Fase {order}", "order": order},
        )

    response = client.post(f"/admin/versions/{version_id}/publish")

    assert response.status_code == 409
    assert error_codes(response) == ["empty_phase", "empty_phase", "missing_final_task"]


def first_task_of(client: TestClient, version_id: int) -> dict:
    return client.get(f"/admin/versions/{version_id}").json()["phases"][0]["tasks"][0]


def test_published_version_cannot_change(
    client: TestClient, database: psycopg.Connection
) -> None:
    version_id = find_one(database, PUBLISHED_VERSION)["id"]
    tree = client.get(f"/admin/versions/{version_id}").json()
    phase_id = tree["phases"][0]["id"]
    task_id = first_task_of(client, version_id)["id"]

    phase = client.post(
        f"/admin/versions/{version_id}/phases", json={"name": "X", "order": 99}
    )
    task = client.post(
        f"/admin/phases/{phase_id}/tasks", json={"name": "X", "order": 99}
    )
    material = client.post(
        f"/admin/tasks/{task_id}/materials",
        json={"title": "X", "type": "pdf", "url": "https://x.es"},
    )
    publish = client.post(f"/admin/versions/{version_id}/publish")

    for response in (phase, task, material, publish):
        assert response.status_code == 409
        assert error_codes(response) == ["version_not_draft"]
    assert publish.json()["detail"][0]["message"].startswith(
        "Esta versión ya está publicada"
    )
    assert tree["publishIssues"] == []


def test_replaced_version_cannot_be_published_again(
    client: TestClient, database: psycopg.Connection
) -> None:
    versions = find_one(database, DRAFT_NEXT_TO_PUBLISHED)
    client.post(f"/admin/versions/{versions['draft_id']}/publish")

    response = client.post(f"/admin/versions/{versions['published_id']}/publish")

    assert response.status_code == 409
    assert response.json()["detail"][0]["message"].startswith(
        "Esta versión ya no está en uso"
    )


def test_archived_work_is_gone_for_the_api(
    client: TestClient, database: psycopg.Connection
) -> None:
    program = create_finland_program(client)
    version_id = program["draftVersionId"]
    url = f"/admin/versions/{version_id}/phases"
    kept = client.post(url, json={"name": "Papeles", "order": 1}).json()["id"]
    archived = client.post(url, json={"name": "Vieja", "order": 2}).json()["id"]
    final = {"isMilestone": True, "requiresValidation": True, "isFinal": True}
    client.post(
        f"/admin/phases/{kept}/tasks", json={"name": "Empieza", "order": 1, **final}
    )
    old_task = client.post(
        f"/admin/phases/{kept}/tasks", json={"name": "Vieja", "order": 2, **final}
    ).json()["id"]
    database.execute(
        "UPDATE fase SET archivado_en = now(), motivo_archivo = 'test' WHERE id = %(id)s",
        {"id": archived},
    )
    database.execute(
        "UPDATE tarea SET archivado_en = now(), motivo_archivo = 'test' WHERE id = %(id)s",
        {"id": old_task},
    )

    into_archived_phase = client.post(
        f"/admin/phases/{archived}/tasks", json={"name": "X", "order": 1}
    )
    into_archived_task = client.post(
        f"/admin/tasks/{old_task}/materials",
        json={"title": "X", "type": "pdf", "url": "https://x.es"},
    )
    tree = client.get(f"/admin/versions/{version_id}").json()
    summary = client.get(
        "/admin/programs", params={"countryId": program["countryId"]}
    ).json()

    assert into_archived_phase.status_code == into_archived_task.status_code == 404
    assert tree["publishIssues"] == []
    assert (
        summary[0]["versions"][0]["phaseCount"],
        summary[0]["versions"][0]["taskCount"],
    ) == (1, 1)


def test_extra_tasks_are_not_part_of_the_version(
    client: TestClient, database: psycopg.Connection
) -> None:
    program = create_finland_program(client)
    version_id = program["draftVersionId"]
    phase_id = client.post(
        f"/admin/versions/{version_id}/phases", json={"name": "Papeles", "order": 1}
    ).json()["id"]
    extra_id = database.execute(
        "INSERT INTO tarea (fase_id, nombre, orden, profesor_id) "
        "VALUES (%(phase_id)s, 'Extra', 1, (SELECT min(id) FROM profesor)) RETURNING id",
        {"phase_id": phase_id},
    ).fetchone()["id"]

    material = client.post(
        f"/admin/tasks/{extra_id}/materials",
        json={"title": "X", "type": "pdf", "url": "https://x.es"},
    )
    tree = client.get(f"/admin/versions/{version_id}").json()
    summary = client.get(
        "/admin/programs", params={"countryId": program["countryId"]}
    ).json()

    assert material.status_code == 404
    assert tree["phases"][0]["tasks"] == []
    assert summary[0]["versions"][0]["taskCount"] == 0


def test_position_already_taken(client: TestClient) -> None:
    version_id = create_finland_program(client)["draftVersionId"]
    url = f"/admin/versions/{version_id}/phases"
    phase_id = client.post(url, json={"name": "Papeles", "order": 1}).json()["id"]
    client.post(
        f"/admin/phases/{phase_id}/tasks", json={"name": "Pasaporte", "order": 1}
    )

    phase = client.post(url, json={"name": "Otra", "order": 1})
    task = client.post(
        f"/admin/phases/{phase_id}/tasks", json={"name": "DNI", "order": 1}
    )

    assert phase.status_code == task.status_code == 409
    assert phase.json()["detail"][0] == {
        "code": "order_taken",
        "message": "Ya hay una fase en la posición 1.",
    }
    assert task.json()["detail"][0]["message"] == "Ya hay una tarea en la posición 1."


def test_duplicates_and_inactive_country(
    client: TestClient, database: psycopg.Connection
) -> None:
    program = create_finland_program(client)
    country_id = program["countryId"]

    country = client.post("/admin/countries", json={"code": "IE", "name": "Otro"})
    same_name = client.post(
        "/admin/programs", json={"countryId": country_id, "name": "au pair finlandia"}
    )
    database.execute(
        "UPDATE pais SET activo = false WHERE id = %(id)s", {"id": country_id}
    )
    inactive = client.post(
        "/admin/programs", json={"countryId": country_id, "name": "Primaria"}
    )

    assert error_codes(country) == ["country_exists"]
    assert error_codes(same_name) == ["program_exists"]
    assert error_codes(inactive) == ["country_inactive"]


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("get", "/admin/versions/999999", None),
        ("post", "/admin/versions/999999/phases", {"name": "X", "order": 1}),
        ("post", "/admin/phases/999999/tasks", {"name": "X", "order": 1}),
        (
            "post",
            "/admin/tasks/999999/materials",
            {"title": "X", "type": "pdf", "url": "https://x.es"},
        ),
        ("post", "/admin/versions/999999/publish", None),
        ("post", "/admin/programs", {"countryId": 999999, "name": "X"}),
    ],
)
def test_unknown_resources_return_404(
    client: TestClient, method: str, path: str, body
) -> None:
    response = client.request(method, path, json=body)

    assert response.status_code == 404
    assert response.json()["detail"][0]["message"] == "No encontrado."
