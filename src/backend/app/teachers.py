"""Teacher view: her journey and checking off tasks. The teacher is identified by profesor.codigo."""

from datetime import date
from typing import Annotated

import psycopg
from fastapi import APIRouter, Depends, status

from app.database import Connection
from app.errors import api_error
from app.journey import TeacherCase, build_journey, get_today
from app.schemas import (
    Journey,
    JourneyPhase,
    JourneyTask,
    Material,
    TaskCompletionRequest,
)

router = APIRouter(prefix="/teachers", tags=["profe"])
Today = Annotated[date, Depends(get_today)]

CASE_QUERY = """
SELECT p.id, p.codigo AS code, pr.nombre AS program, pa.nombre AS country_name, p.estado AS status,
       p.fecha_inicio AS start_date, p.programa_version_id AS version_id
FROM profesor p
JOIN programa pr ON pr.id = p.programa_id
JOIN pais pa ON pa.id = pr.pais_id
WHERE p.codigo = %(code)s
"""

# Her version's phases and tasks (ADR-010) and her own extra tasks, archived work included: its dates
# count, and journey.py hides what she had not done. An unarchived task she had already gone past
# reaches her as an extra copy; the original stays archived for her since the day she was told so.
JOURNEY_TASKS_QUERY = """
SELECT f.id AS phase_id, f.nombre AS phase_name, f.orden AS phase_order,
       f.archivado_en IS NOT NULL AS phase_is_archived, f.archivado_en::date AS phase_archived_on,
       t.id, t.nombre AS name, t.descripcion AS description, t.orden AS "order",
       t.obligatoria AS is_required, t.es_hito AS is_milestone,
       t.requiere_validacion AS requires_validation, t.es_final AS is_final,
       t.profesor_id IS NOT NULL AS is_extra,
       (t.archivado_en IS NOT NULL OR extra_copy.creado_en IS NOT NULL) AS is_archived,
       CASE WHEN extra_copy.creado_en IS NULL THEN t.archivado_en::date
            ELSE (SELECT max(n.creado_en)::date FROM novedad n
                  WHERE n.profesor_id = %(case_id)s AND n.tipo = 'archivo'
                    AND (n.tarea_id = t.id OR n.fase_id = f.id)
                    AND n.creado_en <= extra_copy.creado_en)
       END AS archived_on,
       g.id AS progress_id, g.estado AS progress_status, g.fecha_real AS completed_at, g.nota AS note
FROM fase f
JOIN tarea t ON t.fase_id = f.id AND (t.profesor_id IS NULL OR t.profesor_id = %(case_id)s)
LEFT JOIN progreso g ON g.tarea_id = t.id AND g.profesor_id = %(case_id)s
LEFT JOIN LATERAL (
    SELECT x.creado_en FROM tarea x JOIN fase xf ON xf.id = x.fase_id
    WHERE x.profesor_id = %(case_id)s AND xf.programa_version_id = %(version_id)s
      AND x.origen_id = coalesce(t.origen_id, t.id)
    ORDER BY x.id LIMIT 1
) extra_copy ON t.profesor_id IS NULL AND (g.id IS NULL OR g.estado = 'rechazada')
WHERE f.programa_version_id = %(version_id)s
ORDER BY f.orden, t.profesor_id IS NOT NULL, t.orden, t.id
"""

MATERIALS_QUERY = """
SELECT tarea_id AS task_id, tipo AS type, titulo AS title, ruta_gcs AS url
FROM material
WHERE tarea_id = ANY(%(task_ids)s) AND archivado_en IS NULL
ORDER BY id
"""

MARK_COMPLETED = """
INSERT INTO progreso (profesor_id, tarea_id, estado, fecha_real, completada_en)
VALUES (%(case_id)s, %(task_id)s, 'completada', %(today)s, now())
ON CONFLICT (profesor_id, tarea_id) DO UPDATE
SET estado = 'completada', fecha_real = EXCLUDED.fecha_real, completada_en = now(),
    validada_por = NULL, validada_en = NULL, nota = NULL
WHERE progreso.estado = 'rechazada'
"""

# The condition lives in the DELETE itself: a validation saved after the journey was read is
# never deleted (the review locks the row, so this DELETE waits and then sees 'validada').
UNMARK_UNLESS_VALIDATED = """
DELETE FROM progreso
WHERE profesor_id = %(case_id)s AND tarea_id = %(task_id)s AND estado <> 'validada'
"""

IS_VALIDATED = """
SELECT 1 FROM progreso
WHERE profesor_id = %(case_id)s AND tarea_id = %(task_id)s AND estado = 'validada'
"""


def find_case(connection: psycopg.Connection, code: str) -> TeacherCase:
    row = connection.execute(CASE_QUERY, {"code": code}).fetchone()
    if row is None:
        raise api_error(
            status.HTTP_404_NOT_FOUND, "teacher_not_found", "No existe esa profe"
        )
    return TeacherCase(**row)


def fetch_materials(
    connection: psycopg.Connection, task_ids: list[int]
) -> dict[int, list]:
    materials: dict[int, list] = {}
    for row in connection.execute(MATERIALS_QUERY, {"task_ids": task_ids}):
        materials.setdefault(row.pop("task_id"), []).append(Material(**row))
    return materials


def fetch_phases(
    connection: psycopg.Connection, case: TeacherCase
) -> list[JourneyPhase]:
    params = {"case_id": case.id, "version_id": case.version_id}
    rows = connection.execute(JOURNEY_TASKS_QUERY, params).fetchall()
    materials = fetch_materials(connection, [row["id"] for row in rows])
    phases: dict[int, JourneyPhase] = {}
    for row in rows:
        phase_id = row.pop("phase_id")
        phase = phases.setdefault(
            phase_id,
            JourneyPhase(
                id=phase_id,
                name=row.pop("phase_name"),
                order=row.pop("phase_order"),
                is_archived=row.pop("phase_is_archived"),
                archived_on=row.pop("phase_archived_on"),
                tasks=[],
            ),
        )
        task = {
            key: value for key, value in row.items() if not key.startswith("phase_")
        }
        phase.tasks.append(JourneyTask(**task, materials=materials.get(row["id"], [])))
    return list(phases.values())


def load_journey(
    connection: psycopg.Connection, case: TeacherCase, today: date
) -> Journey:
    return build_journey(case, fetch_phases(connection, case), today)


def find_task(journey: Journey, task_id: int) -> JourneyTask:
    """Only tasks she can see can be checked off: same version, hers if extra, not archived."""
    for phase in journey.phases:
        for task in phase.tasks:
            if task.id == task_id and not task.is_archived and not phase.is_archived:
                return task
    raise api_error(
        status.HTTP_404_NOT_FOUND, "task_not_found", "Esa tarea no está en tu recorrido"
    )


def ensure_case_is_open(case: TeacherCase) -> None:
    if not case.is_open:
        raise api_error(
            status.HTTP_409_CONFLICT,
            "case_closed",
            "Este caso está cerrado: ya no se pueden marcar tareas",
        )


def unmark_task(
    connection: psycopg.Connection, case: TeacherCase, task: JourneyTask
) -> None:
    params = {"case_id": case.id, "task_id": task.id}
    connection.execute(UNMARK_UNLESS_VALIDATED, params)
    if connection.execute(IS_VALIDATED, params).fetchone() is not None:
        raise api_error(
            status.HTTP_409_CONFLICT,
            "task_already_validated",
            "El equipo ya ha validado esta tarea: no se puede desmarcar",
        )


@router.get("/{code}/journey")
def get_journey(code: str, connection: Connection, today: Today) -> Journey:
    """Recorrido de la profe: fases de su versión, tareas, materiales, su progreso y la fase actual."""
    return load_journey(connection, find_case(connection, code), today)


@router.put("/{code}/tasks/{task_id}")
def set_task_completed(
    code: str,
    task_id: int,
    body: TaskCompletionRequest,
    connection: Connection,
    today: Today,
) -> Journey:
    """Marca o desmarca una tarea. Marcar una rechazada la reenvía al equipo. Devuelve el recorrido."""
    case = find_case(connection, code)
    ensure_case_is_open(case)
    task = find_task(load_journey(connection, case, today), task_id)
    if body.is_completed:
        connection.execute(
            MARK_COMPLETED, {"case_id": case.id, "task_id": task.id, "today": today}
        )
    else:
        unmark_task(connection, case, task)
    return load_journey(connection, case, today)
