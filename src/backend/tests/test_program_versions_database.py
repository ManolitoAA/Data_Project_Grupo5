"""Copying versions, starting programs from another one and retiring them (issue #42), with the seed."""

import psycopg
import pytest
from fastapi.testclient import TestClient

from tests.test_journey_config_database import (
    create_finland_program,
    error_codes,
    find_one,
)

# Published versions of programs without a draft: they can be copied.
COPYABLE_VERSION = """
SELECT v.id, v.programa_id AS program_id, v.numero AS number
FROM programa_version v
WHERE v.estado = 'publicada' AND NOT EXISTS (
    SELECT 1 FROM programa_version d
    WHERE d.programa_id = v.programa_id AND d.estado = 'borrador')
ORDER BY v.id LIMIT 1
"""

# Task each copied task comes from, and whether that one is itself a copy.
ORIGINS = """
SELECT t.origen_id AS origin_id, o.origen_id IS NOT NULL AS origin_is_a_copy
FROM tarea t
JOIN fase f       ON f.id = t.fase_id
LEFT JOIN tarea o ON o.id = t.origen_id
WHERE f.programa_version_id = %(version_id)s
"""

# A simulated teacher who starts today with this version. There is no endpoint for it yet.
NEW_TEACHER = """
WITH new_user AS (
    INSERT INTO usuario (email, nombre, rol)
    VALUES ('profe_nueva@example.test', 'Profe Simulada Nueva', 'profe') RETURNING id)
INSERT INTO profesor (usuario_id, codigo, programa_id, programa_version_id, fecha_inicio,
                      estado_desde, origen)
SELECT (SELECT id FROM new_user), 'PN-F1NNEW', programa_id, id,
       current_date, current_date, 'app'
FROM programa_version WHERE id = %(version_id)s
"""


@pytest.fixture
def source(client: TestClient, database: psycopg.Connection) -> dict:
    version = find_one(database, COPYABLE_VERSION)
    return client.get(f"/admin/versions/{version['id']}").json()


def content(tree: dict) -> list:
    """What a copy must keep: everything live, without ids."""

    def live(items: list[dict]) -> list[dict]:
        return [item for item in items if item["archivedAt"] is None]

    def fields(item: dict) -> dict:
        ignored = {"id", "isNew", "tasks", "materials"}
        return {key: value for key, value in item.items() if key not in ignored}

    return [
        (
            fields(phase),
            [
                (fields(task), [fields(m) for m in live(task["materials"])])
                for task in live(phase["tasks"])
            ],
        )
        for phase in live(tree["phases"])
    ]


def test_copy_is_a_new_draft_with_the_same_content(
    client: TestClient,
    source: dict,
) -> None:
    response = client.post(f"/admin/versions/{source['id']}/copy")

    copy = response.json()
    assert response.status_code == 201
    assert (copy["status"], copy["number"]) == ("borrador", source["number"] + 1)
    assert content(copy) == content(source)
    assert any(t["materials"] for p in copy["phases"] for t in p["tasks"])
    assert copy["publishIssues"] == []
    assert not any(t["isNew"] for p in copy["phases"] for t in p["tasks"])


def test_only_one_draft_per_program(client: TestClient, source: dict) -> None:
    client.post(f"/admin/versions/{source['id']}/copy")

    again = client.post(f"/admin/versions/{source['id']}/copy")
    empty = client.post(f"/admin/programs/{source['programId']}/versions")

    assert again.status_code == empty.status_code == 409
    assert error_codes(again) == error_codes(empty) == ["draft_exists"]


def test_copy_of_a_copy_still_points_to_the_original_tasks(
    client: TestClient,
    database: psycopg.Connection,
    source: dict,
) -> None:
    second = client.post(f"/admin/versions/{source['id']}/copy").json()
    client.post(f"/admin/versions/{second['id']}/publish")
    third = client.post(f"/admin/versions/{second['id']}/copy").json()

    origins = database.execute(ORIGINS, {"version_id": third["id"]}).fetchall()

    assert third["number"] == source["number"] + 2
    assert {o["origin_id"] for o in origins} == {
        t["id"] for p in source["phases"] for t in p["tasks"] if not t["archivedAt"]
    }
    assert not any(o["origin_is_a_copy"] for o in origins)


def test_copy_leaves_out_archived_work_and_extra_tasks(
    client: TestClient,
    database: psycopg.Connection,
    source: dict,
) -> None:
    archived_phase = source["phases"][0]
    phase = next(p for p in source["phases"][1:] if len(p["tasks"]) > 1)
    archived_task, kept_task = [t for t in phase["tasks"] if not t["archivedAt"]][:2]
    for table, node_id in (
        ("fase", archived_phase["id"]),
        ("tarea", archived_task["id"]),
    ):
        database.execute(
            f"UPDATE {table} SET archivado_en = now(), motivo_archivo = 'test' WHERE id = %(id)s",
            {"id": node_id},
        )
    for title, archived_at in (("Viejo", "2026-12-01"), ("Vigente", None)):
        database.execute(
            "INSERT INTO material (tarea_id, titulo, tipo, ruta_gcs, subido_por, archivado_en, "
            "motivo_archivo) VALUES (%(task_id)s, %(title)s, 'pdf', 'https://x.es', 1, "
            "%(archived_at)s::date, CASE WHEN %(archived_at)s::date IS NOT NULL THEN 'test' END)",
            {"task_id": kept_task["id"], "title": title, "archived_at": archived_at},
        )
    # Same position as a journey task: it must not duplicate its materials either.
    database.execute(
        "INSERT INTO tarea (fase_id, nombre, orden, profesor_id) "
        "VALUES (%(phase_id)s, 'Extra', %(order)s, (SELECT min(id) FROM profesor))",
        {"phase_id": phase["id"], "order": kept_task["order"]},
    )

    copy = client.post(f"/admin/versions/{source['id']}/copy").json()

    names = [t["name"] for p in copy["phases"] for t in p["tasks"]]
    materials = [
        m["title"] for p in copy["phases"] for t in p["tasks"] for m in t["materials"]
    ]
    assert content(copy) == content(
        client.get(f"/admin/versions/{source['id']}").json()
    )
    assert archived_phase["name"] not in [p["name"] for p in copy["phases"]]
    assert "Extra" not in names
    assert (materials.count("Vigente"), materials.count("Viejo")) == (1, 0)


def test_new_program_from_another_one_can_be_published(
    client: TestClient,
    database: psycopg.Connection,
    source: dict,
) -> None:
    country_id = create_finland_program(client)["countryId"]

    response = client.post(
        "/admin/programs",
        json={
            "countryId": country_id,
            "name": "Primaria Finlandia",
            "copyFromVersionId": source["id"],
        },
    )

    program = response.json()
    assert response.status_code == 201
    draft = client.get(f"/admin/versions/{program['draftVersionId']}").json()
    origins = database.execute(ORIGINS, {"version_id": draft["id"]}).fetchall()
    assert draft["number"] == 1
    assert content(draft) == content(source)
    assert {o["origin_id"] for o in origins} == {None}
    published = client.post(f"/admin/versions/{draft['id']}/publish")
    assert published.status_code == 200

    database.execute(NEW_TEACHER, {"version_id": draft["id"]})
    journey = client.get("/teachers/PN-F1NNEW/journey").json()
    assert (journey["program"], journey["countryName"]) == (
        "Primaria Finlandia",
        "Finlandia",
    )


def test_new_program_from_an_unknown_version_is_not_created(
    client: TestClient,
) -> None:
    country_id = create_finland_program(client)["countryId"]

    response = client.post(
        "/admin/programs",
        json={"countryId": country_id, "name": "Otro", "copyFromVersionId": 999999},
    )

    listed = client.get("/admin/programs", params={"countryId": country_id}).json()
    assert response.status_code == 404
    assert error_codes(response) == ["version_not_found"]
    assert [program["name"] for program in listed] == ["Au pair Finlandia"]


def test_empty_version(client: TestClient, source: dict) -> None:
    response = client.post(f"/admin/programs/{source['programId']}/versions")

    draft = response.json()
    assert response.status_code == 201
    assert (draft["status"], draft["number"]) == ("borrador", source["number"] + 1)
    assert draft["phases"] == []
    assert [issue["code"] for issue in draft["publishIssues"]] == ["no_phases"]


def test_retired_program_is_not_copied_nor_published(
    client: TestClient,
    database: psycopg.Connection,
    source: dict,
) -> None:
    program_url = f"/admin/programs/{source['programId']}"
    draft = client.post(f"/admin/versions/{source['id']}/copy").json()
    teacher = database.execute(
        "SELECT codigo FROM profesor WHERE programa_version_id = %(id)s ORDER BY id LIMIT 1",
        {"id": source["id"]},
    ).fetchone()["codigo"]
    journey = client.get(f"/teachers/{teacher}/journey").json()

    retired = client.post(f"{program_url}/retire")
    blocked = [
        client.post(f"/admin/versions/{source['id']}/copy"),
        client.post(f"{program_url}/versions"),
        client.post(f"/admin/versions/{draft['id']}/publish"),
        client.post(
            "/admin/programs",
            json={"countryId": 1, "name": "Otro", "copyFromVersionId": source["id"]},
        ),
    ]
    again = client.post(f"{program_url}/retire")

    assert retired.status_code == 200
    assert retired.json()["isActive"] is False
    assert [r.status_code for r in blocked] == [409] * 4
    assert [error_codes(r) for r in blocked] == [["program_retired"]] * 4
    assert (again.status_code, error_codes(again)) == (409, ["already_retired"])
    assert client.get(f"/teachers/{teacher}/journey").json() == journey
    tree = client.get(f"/admin/versions/{source['id']}").json()
    assert (source["isProgramActive"], tree["isProgramActive"]) == (True, False)

    reactivated = client.post(f"{program_url}/reactivate")
    not_retired = client.post(f"{program_url}/reactivate")

    assert reactivated.json()["isActive"] is True
    assert (not_retired.status_code, error_codes(not_retired)) == (409, ["not_retired"])
    assert client.post(f"/admin/versions/{draft['id']}/publish").status_code == 200


@pytest.mark.parametrize(
    ("path", "code"),
    [
        ("/admin/versions/999999/copy", "version_not_found"),
        ("/admin/programs/999999/versions", "program_not_found"),
        ("/admin/programs/999999/retire", "program_not_found"),
        ("/admin/programs/999999/reactivate", "program_not_found"),
    ],
)
def test_unknown_program_or_version(
    client: TestClient,
    path: str,
    code: str,
) -> None:
    response = client.post(path)

    assert response.status_code == 404
    assert error_codes(response) == [code]


def test_copy_leaves_out_what_was_archived_and_the_extra_copies_of_recovered_work(
    client: TestClient, database: psycopg.Connection, source: dict
) -> None:
    recovered, archived = [
        t for t in source["phases"][0]["tasks"] if t["archivedAt"] is None
    ][:2]
    reason = {"reason": "Ya no lo piden"}
    # Nobody has done it yet: those already in later phases get it back as an extra copy.
    database.execute(
        "DELETE FROM progreso WHERE tarea_id = %(id)s", {"id": recovered["id"]}
    )
    client.post(f"/admin/tasks/{recovered['id']}/archive", json=reason)
    client.post(f"/admin/tasks/{recovered['id']}/unarchive")
    copies = database.execute(
        "SELECT count(*) AS n FROM tarea WHERE origen_id = %(id)s AND profesor_id IS NOT NULL",
        {"id": recovered["id"]},
    ).fetchone()["n"]
    client.post(f"/admin/tasks/{archived['id']}/archive", json=reason)

    copy = client.post(f"/admin/versions/{source['id']}/copy").json()

    names = [t["name"] for p in copy["phases"] for t in p["tasks"]]
    assert copies > 0
    assert names.count(recovered["name"]) == 1
    assert archived["name"] not in names
    assert content(copy) == content(
        client.get(f"/admin/versions/{source['id']}").json()
    )


def test_journey_of_a_retired_program_can_still_change(
    client: TestClient, source: dict
) -> None:
    client.post(f"/admin/programs/{source['programId']}/retire")
    phase = source["phases"][-2]
    url = f"/admin/phases/{phase['id']}"

    renamed = client.patch(url, json={"name": "Nombre corregido"})
    archived = client.post(f"{url}/archive", json={"reason": "Ya no lo piden"})
    recovered = client.post(f"{url}/unarchive")

    assert [r.status_code for r in (renamed, archived, recovered)] == [200] * 3
    assert archived.json()["notifiedTeachers"] > 0
