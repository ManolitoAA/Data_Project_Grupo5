"""Teacher view: her journey and checking off tasks. The teacher is identified by profesor.codigo."""

from datetime import date
from typing import Annotated

import psycopg
from fastapi import APIRouter, Depends, status

from app.database import Connection, IdInPath, TeacherCodeInPath
from app.errors import api_error
from app.journey import TeacherCase, get_today
from app.journey_data import find_case, load_journey
from app.schemas import Journey, JourneyTask, TaskCompletionRequest

router = APIRouter(prefix="/teachers", tags=["profe"])
Today = Annotated[date, Depends(get_today)]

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
def get_journey(
    code: TeacherCodeInPath, connection: Connection, today: Today
) -> Journey:
    """Recorrido de la profe: fases de su versión, tareas, materiales, su progreso y la fase actual."""
    return load_journey(connection, find_case(connection, code), today)


@router.put("/{code}/tasks/{task_id}")
def set_task_completed(
    code: TeacherCodeInPath,
    task_id: IdInPath,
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
