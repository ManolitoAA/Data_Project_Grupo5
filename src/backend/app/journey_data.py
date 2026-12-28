"""Reading journeys from the database: one teacher or many in a single query.

The rules that turn these rows into a journey live in app/journey.py; this module only reads.
"""

from datetime import date

import psycopg
from fastapi import status

from app.archive_sql import ARCHIVE_COLUMNS, EXTRA_COPY_JOIN
from app.errors import api_error
from app.journey import TeacherCase, build_journey
from app.pace_data import add_paces
from app.schemas import Journey, JourneyPhase, JourneyTask, Material

CASE_COLUMNS = """
SELECT p.id, p.codigo AS code, pr.id AS program_id, pr.nombre AS program,
       pa.codigo AS country, pa.nombre AS country_name, p.estado AS status,
       p.estado_desde AS status_since, p.fecha_inicio AS start_date,
       p.programa_version_id AS version_id
FROM profesor p
JOIN programa pr ON pr.id = p.programa_id
JOIN pais pa     ON pa.id = pr.pais_id
"""

CASE_BY_CODE = CASE_COLUMNS + "WHERE p.codigo = %(code)s"

OPEN_CASES = (
    CASE_COLUMNS
    + """
WHERE p.estado IN ('activa', 'pausada')
  AND (%(program_id)s::int IS NULL OR pr.id = %(program_id)s)
ORDER BY p.codigo
"""
)

# Each case's own version (ADR-010), with her extra tasks only. Archived work comes too:
# its dates count, and app/journey.py hides what she had not done.
JOURNEY_TASKS = f"""
SELECT p.id AS case_id,
       f.id AS phase_id, f.nombre AS phase_name, f.orden AS phase_order,
       t.id, t.nombre AS name, t.descripcion AS description, t.orden AS "order",
       t.obligatoria AS is_required, t.es_hito AS is_milestone,
       t.requiere_validacion AS requires_validation, t.es_final AS is_final,
       t.profesor_id IS NOT NULL AS is_extra,{ARCHIVE_COLUMNS},
       g.id AS progress_id, g.estado AS progress_status, g.fecha_real AS completed_at,
       g.validada_en::date AS reviewed_at, g.nota AS note
FROM profesor p
JOIN fase f  ON f.programa_version_id = p.programa_version_id
JOIN tarea t ON t.fase_id = f.id AND (t.profesor_id IS NULL OR t.profesor_id = p.id)
LEFT JOIN progreso g ON g.tarea_id = t.id AND g.profesor_id = p.id{EXTRA_COPY_JOIN}WHERE p.id = ANY(%(case_ids)s)
ORDER BY p.id, f.orden, t.profesor_id IS NOT NULL, t.orden, t.id
"""

MATERIALS = """
SELECT tarea_id AS task_id, tipo AS type, titulo AS title, ruta_gcs AS url
FROM material
WHERE tarea_id = ANY(%(task_ids)s) AND archivado_en IS NULL
ORDER BY id
"""


def find_case(connection: psycopg.Connection, code: str) -> TeacherCase:
    row = connection.execute(CASE_BY_CODE, {"code": code}).fetchone()
    if row is None:
        raise api_error(
            status.HTTP_404_NOT_FOUND, "teacher_not_found", "No existe esa profe"
        )
    return TeacherCase(**row)


def find_open_cases(
    connection: psycopg.Connection, program_id: int | None
) -> list[TeacherCase]:
    rows = connection.execute(OPEN_CASES, {"program_id": program_id}).fetchall()
    return [TeacherCase(**row) for row in rows]


def fetch_materials(
    connection: psycopg.Connection, task_ids: list[int]
) -> dict[int, list[Material]]:
    materials: dict[int, list[Material]] = {}
    for row in connection.execute(MATERIALS, {"task_ids": task_ids}):
        materials.setdefault(row.pop("task_id"), []).append(Material(**row))
    return materials


def phase_from_row(row: dict) -> JourneyPhase:
    return JourneyPhase(
        id=row["phase_id"],
        name=row["phase_name"],
        order=row["phase_order"],
        is_archived=row["phase_is_archived"],
        archived_on=row["phase_archived_on"],
        tasks=[],
    )


def task_from_row(row: dict, materials: dict[int, list[Material]]) -> JourneyTask:
    fields = {
        key: value
        for key, value in row.items()
        if key != "case_id" and not key.startswith("phase_")
    }
    return JourneyTask(**fields, materials=materials.get(row["id"], []))


def fetch_phases_by_case(
    connection: psycopg.Connection, case_ids: list[int]
) -> dict[int, list[JourneyPhase]]:
    rows = connection.execute(JOURNEY_TASKS, {"case_ids": case_ids}).fetchall()
    materials = fetch_materials(connection, list({row["id"] for row in rows}))
    phases_by_case: dict[int, dict[int, JourneyPhase]] = {}
    for row in rows:
        phases = phases_by_case.setdefault(row["case_id"], {})
        phase = phases.setdefault(row["phase_id"], phase_from_row(row))
        phase.tasks.append(task_from_row(row, materials))
    return {
        case_id: list(phases.values()) for case_id, phases in phases_by_case.items()
    }


def load_journeys_without_pace(
    connection: psycopg.Connection, cases: list[TeacherCase], today: date
) -> list[Journey]:
    phases_by_case = fetch_phases_by_case(connection, [case.id for case in cases])
    return [
        build_journey(case, phases_by_case.get(case.id, []), today) for case in cases
    ]


def load_journey_without_pace(
    connection: psycopg.Connection, case: TeacherCase, today: date
) -> Journey:
    """For changes that go teacher by teacher and only need her phase: skips the history."""
    return load_journeys_without_pace(connection, [case], today)[0]


def load_journeys(
    connection: psycopg.Connection, cases: list[TeacherCase], today: date
) -> list[Journey]:
    journeys = load_journeys_without_pace(connection, cases, today)
    return add_paces(connection, cases, journeys, today)


def load_journey(
    connection: psycopg.Connection, case: TeacherCase, today: date
) -> Journey:
    return load_journeys(connection, [case], today)[0]
