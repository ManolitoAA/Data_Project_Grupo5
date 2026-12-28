"""Team view: the queue of tasks waiting for validation, and validating or rejecting them."""

from datetime import date
from typing import Annotated

import psycopg
from fastapi import APIRouter, Depends, Query, status

from app.database import Connection
from app.errors import api_error
from app.journey import get_today
from app.schemas import PendingValidation, ReviewRequest, ReviewResult

router = APIRouter(prefix="/admin", tags=["equipo"])
Today = Annotated[date, Depends(get_today)]

# No login until 20/01: every review is signed by the demo staff user of the seed.
DEMO_STAFF_USER_ID = 1

PENDING_QUERY = """
SELECT g.id AS progress_id, p.codigo AS teacher_code, pr.nombre AS program,
       f.nombre AS phase_name, t.nombre AS task_name, g.fecha_real AS submitted_on
FROM progreso g
JOIN tarea t     ON t.id = g.tarea_id
JOIN fase f      ON f.id = t.fase_id
JOIN profesor p  ON p.id = g.profesor_id
JOIN programa pr ON pr.id = p.programa_id
WHERE g.estado = 'completada'
  AND t.requiere_validacion
  AND t.archivado_en IS NULL AND f.archivado_en IS NULL
  AND p.estado IN ('activa', 'pausada')
  AND (%(program)s::text IS NULL OR pr.nombre = %(program)s)
  AND (%(phase_id)s::int IS NULL OR f.id = %(phase_id)s)
ORDER BY g.fecha_real, g.id
"""

PROGRESS_QUERY = """
SELECT g.id, g.estado AS status,
       (t.archivado_en IS NOT NULL OR f.archivado_en IS NOT NULL) AS is_archived,
       t.requiere_validacion AS requires_validation,
       t.es_final AS is_final, p.id AS case_id, p.codigo AS teacher_code, p.estado AS case_status
FROM progreso g
JOIN tarea t    ON t.id = g.tarea_id
JOIN fase f     ON f.id = t.fase_id
JOIN profesor p ON p.id = g.profesor_id
WHERE g.id = %(progress_id)s
FOR UPDATE OF g, p
"""

SAVE_REVIEW = """
UPDATE progreso
SET estado = %(decision)s, validada_por = %(validator)s, validada_en = now(), nota = %(note)s
WHERE id = %(progress_id)s
"""

UNDO_REVIEW = """
UPDATE progreso SET estado = 'completada', validada_por = NULL, validada_en = NULL, nota = NULL
WHERE id = %(progress_id)s
"""

SET_CASE_STATUS = """
UPDATE profesor SET estado = %(status)s, estado_desde = %(today)s WHERE id = %(case_id)s
"""

# Which current progress status each decision may start from.
ALLOWED_FROM = {
    "validada": {"completada"},
    "rechazada": {"completada"},
    "completada": {"validada", "rechazada"},
}


def find_progress(connection: psycopg.Connection, progress_id: int) -> dict:
    row = connection.execute(PROGRESS_QUERY, {"progress_id": progress_id}).fetchone()
    if row is None:
        raise api_error(
            status.HTTP_404_NOT_FOUND, "progress_not_found", "No existe ese progreso"
        )
    return row


def ensure_review_is_allowed(progress: dict, decision: str) -> None:
    if progress["is_archived"]:
        raise api_error(
            status.HTTP_409_CONFLICT,
            "task_archived",
            "Esta tarea está archivada: ya no hace falta revisarla",
        )
    if not progress["requires_validation"]:
        raise api_error(
            status.HTTP_409_CONFLICT,
            "task_not_validatable",
            "Esta tarea no necesita validación",
        )
    if progress["case_status"] == "abandono":
        raise api_error(
            status.HTTP_409_CONFLICT,
            "case_closed",
            "Este caso está cerrado por abandono",
        )
    if progress["status"] not in ALLOWED_FROM[decision]:
        raise api_error(
            status.HTTP_409_CONFLICT,
            "invalid_transition",
            f"No se puede pasar de «{progress['status']}» a «{decision}»",
        )


def save_review(
    connection: psycopg.Connection, progress_id: int, review: ReviewRequest
) -> None:
    if review.decision == "completada":
        connection.execute(UNDO_REVIEW, {"progress_id": progress_id})
        return
    params = {
        "decision": review.decision,
        "validator": DEMO_STAFF_USER_ID,
        "note": review.note,
        "progress_id": progress_id,
    }
    connection.execute(SAVE_REVIEW, params)


def case_status_after(progress: dict, decision: str) -> str:
    """ADR-005: validating the final task moves the case to 'trabajando'; undoing it reopens it."""
    if not progress["is_final"]:
        return progress["case_status"]
    if decision == "validada":
        return "trabajando"
    if progress["case_status"] == "trabajando":
        return "activa"
    return progress["case_status"]


@router.get("/validations")
def list_pending_validations(
    connection: Connection,
    program: str | None = None,
    phase_id: Annotated[int | None, Query(alias="phaseId")] = None,
) -> list[PendingValidation]:
    """Tareas marcadas por la profe que esperan validación, de casos abiertos, las más antiguas primero."""
    params = {"program": program, "phase_id": phase_id}
    return [
        PendingValidation(**row) for row in connection.execute(PENDING_QUERY, params)
    ]


@router.post("/validations/{progress_id}")
def review_task(
    progress_id: int, review: ReviewRequest, connection: Connection, today: Today
) -> ReviewResult:
    """Valida o rechaza (con nota) una tarea pendiente, o deshace la revisión («completada»)."""
    progress = find_progress(connection, progress_id)
    ensure_review_is_allowed(progress, review.decision)
    save_review(connection, progress_id, review)
    new_case_status = case_status_after(progress, review.decision)
    if new_case_status != progress["case_status"]:
        params = {
            "status": new_case_status,
            "today": today,
            "case_id": progress["case_id"],
        }
        connection.execute(SET_CASE_STATUS, params)
    return ReviewResult(
        progress_id=progress_id,
        progress_status=review.decision,
        teacher_code=progress["teacher_code"],
        teacher_status=new_case_status,
    )
