"""Team view: overview of open cases, one teacher's file, and the validation queue and reviews."""

from datetime import date
from typing import Annotated

import psycopg
from fastapi import APIRouter, Depends, Query, status

from app.database import (
    MAX_DATABASE_ID,
    Connection,
    IdInPath,
    ProgramIdFilter,
    TeacherCodeInPath,
)
from app.errors import api_error
from app.journey import get_today
from app.journey_data import find_case, find_open_cases, load_journey, load_journeys
from app.pace import slow_task_name
from app.schemas import (
    PendingValidation,
    ReviewRequest,
    ReviewResult,
    TeacherFile,
    TeamOverview,
)
from app.team import build_overview

router = APIRouter(prefix="/admin", tags=["equipo"])
Today = Annotated[date, Depends(get_today)]

# No login until 20/01: every review is signed by the demo staff user of the seed.
DEMO_STAFF_USER_ID = 1

PENDING_QUERY = """
SELECT g.id AS progress_id, p.codigo AS teacher_code,
       pr.id AS program_id, pr.nombre AS program, pa.codigo AS country,
       f.nombre AS phase_name, t.nombre AS task_name, g.fecha_real AS submitted_at
FROM progreso g
JOIN tarea t     ON t.id = g.tarea_id
JOIN fase f      ON f.id = t.fase_id
JOIN profesor p  ON p.id = g.profesor_id
JOIN programa pr ON pr.id = p.programa_id
JOIN pais pa     ON pa.id = pr.pais_id
WHERE g.estado = 'completada'
  AND t.requiere_validacion
  AND t.archivado_en IS NULL AND f.archivado_en IS NULL
  AND p.estado IN ('activa', 'pausada')
  AND (%(program_id)s::int IS NULL OR pr.id = %(program_id)s)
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

# Phases of each program's published version: the columns of the team's distribution.
PUBLISHED_PHASES = """
SELECT pr.id AS program_id, pr.nombre AS program, pa.codigo AS country,
       f.orden AS "order", f.nombre AS phase_name
FROM programa_version v
JOIN programa pr ON pr.id = v.programa_id
JOIN pais pa     ON pa.id = pr.pais_id
JOIN fase f      ON f.programa_version_id = v.id AND f.archivado_en IS NULL
WHERE v.estado = 'publicada'
  AND (%(program_id)s::int IS NULL OR pr.id = %(program_id)s)
ORDER BY pa.codigo, pr.nombre, f.orden
"""

# Reopening a case must not break "one open case per person" (profesor_un_caso_abierto).
OTHER_OPEN_CASE = """
SELECT 1
FROM profesor other
JOIN profesor this ON this.usuario_id = other.usuario_id
WHERE this.id = %(case_id)s AND other.id <> this.id AND other.estado IN ('activa', 'pausada')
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


def fetch_pending(
    connection: psycopg.Connection, program_id: int | None, phase_id: int | None
) -> list[PendingValidation]:
    params = {"program_id": program_id, "phase_id": phase_id}
    return [
        PendingValidation(**row) for row in connection.execute(PENDING_QUERY, params)
    ]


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


def ensure_case_can_reopen(connection: psycopg.Connection, case_id: int) -> None:
    if connection.execute(OTHER_OPEN_CASE, {"case_id": case_id}).fetchone() is not None:
        raise api_error(
            status.HTTP_409_CONFLICT,
            "another_open_case",
            "Esta profe ya tiene otro caso abierto: no se puede reabrir este",
        )


def case_status_after(progress: dict, decision: str) -> str:
    """ADR-005: validating the final task moves the case to 'trabajando'; undoing it reopens it."""
    if not progress["is_final"]:
        return progress["case_status"]
    if decision == "validada":
        return "trabajando"
    # Known limitation: the previous status is not stored, so undoing always reopens as 'activa',
    # even if the case was 'pausada'. Rare, and pauses cannot be set from the API yet; fix it by
    # storing the previous status when pause management arrives.
    if progress["case_status"] == "trabajando":
        return "activa"
    return progress["case_status"]


@router.get("/overview")
def get_overview(
    connection: Connection, today: Today, program_id: ProgramIdFilter = None
) -> TeamOverview:
    """Profes con el caso abierto (fase actual, días, avance y semáforo), cuántas hay en cada fase y la cola de validación."""
    journeys = load_journeys(connection, find_open_cases(connection, program_id), today)
    published = connection.execute(
        PUBLISHED_PHASES, {"program_id": program_id}
    ).fetchall()
    return build_overview(
        journeys, published, fetch_pending(connection, program_id, None)
    )


@router.get("/teachers/{code}")
def get_teacher_file(
    code: TeacherCodeInPath, connection: Connection, today: Today
) -> TeacherFile:
    """Ficha de una profe para el equipo: su recorrido, la tarea lenta, cuándo empezó y desde cuándo está en su estado."""
    case = find_case(connection, code)
    journey = load_journey(connection, case, today)
    return TeacherFile(
        **journey.model_dump(),
        started_at=case.start_date,
        status_since=case.status_since,
        slow_task_name=slow_task_name(journey),
    )


@router.get("/validations")
def list_pending_validations(
    connection: Connection,
    program_id: ProgramIdFilter = None,
    phase_id: Annotated[
        int | None, Query(alias="phaseId", ge=1, le=MAX_DATABASE_ID)
    ] = None,
) -> list[PendingValidation]:
    """Tareas marcadas por la profe que esperan validación, de casos abiertos, las más antiguas primero."""
    return fetch_pending(connection, program_id, phase_id)


@router.post("/validations/{progress_id}")
def review_task(
    progress_id: IdInPath, review: ReviewRequest, connection: Connection, today: Today
) -> ReviewResult:
    """Valida o rechaza (con nota) una tarea pendiente, o deshace la revisión («completada»)."""
    progress = find_progress(connection, progress_id)
    ensure_review_is_allowed(progress, review.decision)
    save_review(connection, progress_id, review)
    new_case_status = case_status_after(progress, review.decision)
    if new_case_status != progress["case_status"]:
        if new_case_status in ("activa", "pausada"):
            ensure_case_can_reopen(connection, progress["case_id"])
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
