"""Extra tasks (issue #42): a task for one teacher, in her current phase, without changing her progress.

A mass send adds one task per teacher; they share tarea.envio_id so the send can be undone.
"""

from datetime import date, datetime
from typing import Annotated, Literal

import psycopg
from fastapi import APIRouter, Query, status
from pydantic import StringConstraints, model_validator

from app.config_schemas import Name150
from app.database import Connection
from app.journey import TeacherCase
from app.journey_config import DEMO_STAFF_USER_ID, conflict, not_found
from app.journey_data import find_case, load_journey_without_pace
from app.news import create_news
from app.schemas import ApiModel
from app.teachers import Today

router = APIRouter(prefix="/admin", tags=["tareas extraordinarias"])

ShortText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
]


class ExtraTaskCreate(ApiModel):
    name: Name150
    description: str | None = None
    requires_validation: bool = False
    message: ShortText


class ExtraTask(ApiModel):
    id: int
    teacher_code: str
    phase_name: str
    name: str


class Audience(ApiModel):
    scope: Literal["program", "country", "all"]
    program_id: int | None = None
    country_id: int | None = None

    @model_validator(mode="after")
    def target_matches_scope(self) -> "Audience":
        expected = {
            "program": (True, False),
            "country": (False, True),
            "all": (False, False),
        }
        if (
            self.program_id is not None,
            self.country_id is not None,
        ) != expected[self.scope]:
            raise ValueError("Elige un programa, un país o todas las profes")
        return self


class MassExtraTaskCreate(ExtraTaskCreate):
    audience: Audience


class TeacherCount(ApiModel):
    teacher_count: int


class ExtraTaskSend(ApiModel):
    id: int
    name: str
    created_at: datetime
    teacher_count: int
    done_count: int
    undone_at: datetime | None
    programs: list[str]


class UndoRequest(ApiModel):
    reason: ShortText


OPEN_CASES_QUERY = """
SELECT p.id, p.codigo AS code, pr.nombre AS program, pa.nombre AS country_name, p.estado AS status,
       p.estado_desde AS status_since,
       p.fecha_inicio AS start_date, p.programa_version_id AS version_id
FROM profesor p JOIN programa pr ON pr.id = p.programa_id JOIN pais pa ON pa.id = pr.pais_id
WHERE p.estado IN ('activa', 'pausada')
  AND (%(program_id)s::int IS NULL OR pr.id = %(program_id)s)
  AND (%(country_id)s::int IS NULL OR pr.pais_id = %(country_id)s)
ORDER BY p.id
"""

INSERT_EXTRA = """
INSERT INTO tarea (fase_id, nombre, descripcion, orden, requiere_validacion, profesor_id)
VALUES (%(phase_id)s, %(name)s, %(description)s,
        (SELECT coalesce(max(orden), 0) + 1 FROM tarea
         WHERE fase_id = %(phase_id)s AND profesor_id = %(case_id)s),
        %(requires_validation)s, %(case_id)s)
RETURNING id
"""

# Archiving in this version waits for us, so her current phase cannot be archived meanwhile.
LOCK_VERSION = "SELECT 1 FROM programa_version WHERE id = %(version_id)s FOR SHARE"

# The first task of a send is the one the others point to: its id is the id of the send.
MARK_AS_SEND = "UPDATE tarea SET envio_id = %(send_id)s WHERE id = ANY(%(task_ids)s)"

SENDS_QUERY = """
SELECT s.id, s.nombre AS name, s.creado_en AS created_at, count(*) AS teacher_count,
       count(*) FILTER (WHERE g.estado IN ('completada', 'validada')) AS done_count,
       s.archivado_en AS undone_at,
       array_agg(DISTINCT pa.nombre || ' · ' || pr.nombre) AS programs
FROM tarea s
JOIN tarea t     ON t.envio_id = s.id
JOIN profesor p  ON p.id = t.profesor_id
JOIN programa pr ON pr.id = p.programa_id
JOIN pais pa     ON pa.id = pr.pais_id
LEFT JOIN progreso g ON g.tarea_id = t.id AND g.profesor_id = t.profesor_id
WHERE s.envio_id = s.id
GROUP BY s.id
ORDER BY s.creado_en DESC, s.id DESC
"""

SEND_QUERY = """
SELECT nombre AS name, archivado_en IS NOT NULL AS is_undone
FROM tarea WHERE id = %(send_id)s AND envio_id = id
FOR UPDATE
"""

# Open cases that still had it to do: the ones that stop seeing it. Rejected work is not done.
PENDING_OF_SEND = """
SELECT t.id AS task_id, t.profesor_id AS case_id
FROM tarea t
JOIN profesor p ON p.id = t.profesor_id
LEFT JOIN progreso g ON g.tarea_id = t.id AND g.profesor_id = t.profesor_id
                    AND g.estado <> 'rechazada'
WHERE t.envio_id = %(send_id)s AND g.id IS NULL AND p.estado IN ('activa', 'pausada')
ORDER BY t.id
"""

ARCHIVE_SEND = """
UPDATE tarea SET archivado_en = now(), motivo_archivo = %(reason)s WHERE envio_id = %(send_id)s
"""


def add_extra_task(
    connection: psycopg.Connection,
    case: TeacherCase,
    task: ExtraTaskCreate,
    today: date,
) -> ExtraTask | None:
    """None when she has no current phase (everything done, waiting for the final validation)."""
    connection.execute(LOCK_VERSION, {"version_id": case.version_id})
    journey = load_journey_without_pace(connection, case, today)
    phase = next((p for p in journey.phases if p.id == journey.current_phase_id), None)
    if phase is None:
        return None
    params = {
        "phase_id": phase.id,
        "case_id": case.id,
        **task.model_dump(include={"name", "description", "requires_validation"}),
    }
    task_id = connection.execute(INSERT_EXTRA, params).fetchone()["id"]
    create_news(
        connection,
        [case.id],
        "extraordinaria",
        task.message,
        DEMO_STAFF_USER_ID,
        task_id=task_id,
    )
    return ExtraTask(
        id=task_id, teacher_code=case.code, phase_name=phase.name, name=task.name
    )


def find_open_cases(
    connection: psycopg.Connection, audience: Audience
) -> list[TeacherCase]:
    for table, target_id in (
        ("programa", audience.program_id),
        ("pais", audience.country_id),
    ):
        if (
            target_id is not None
            and not connection.execute(
                f"SELECT 1 FROM {table} WHERE id = %(id)s", {"id": target_id}
            ).fetchone()
        ):
            raise not_found("audience_not_found")
    rows = connection.execute(
        OPEN_CASES_QUERY, audience.model_dump(exclude={"scope"})
    ).fetchall()
    return [TeacherCase(**row) for row in rows]


@router.post("/teachers/{code}/extra-tasks", status_code=status.HTTP_201_CREATED)
def create_extra_task(
    code: str, task: ExtraTaskCreate, connection: Connection, today: Today
) -> ExtraTask:
    """Añade una tarea extraordinaria a una profe, en su fase actual, con su novedad."""
    case = find_case(connection, code)
    if not case.is_open:
        raise conflict(
            "case_closed",
            "Esta profe ya terminó o abandonó: no se le pueden añadir tareas.",
        )
    created = add_extra_task(connection, case, task, today)
    if created is None:
        raise conflict(
            "no_current_phase",
            "Esta profe no tiene ninguna fase en curso: no hay dónde añadir la tarea.",
        )
    return created


@router.get("/extra-tasks/audience")
def count_audience(
    audience: Annotated[Audience, Query()], connection: Connection
) -> TeacherCount:
    """A cuántas profes en curso llegaría una tarea masiva (para confirmar antes de enviarla)."""
    return TeacherCount(teacher_count=len(find_open_cases(connection, audience)))


@router.post("/extra-tasks", status_code=status.HTTP_201_CREATED)
def create_mass_extra_task(
    task: MassExtraTaskCreate, connection: Connection, today: Today
) -> TeacherCount:
    """Añade la misma tarea a todas las profes en curso del alcance: una tarea y una novedad por profe."""
    cases = find_open_cases(connection, task.audience)
    created = [add_extra_task(connection, case, task, today) for case in cases]
    task_ids = [extra.id for extra in created if extra is not None]
    if not task_ids:
        raise conflict("no_open_cases", "No hay profes en curso en ese alcance.")
    connection.execute(MARK_AS_SEND, {"send_id": task_ids[0], "task_ids": task_ids})
    return TeacherCount(teacher_count=len(task_ids))


@router.get("/extra-tasks")
def list_sends(connection: Connection) -> list[ExtraTaskSend]:
    """Envíos masivos, los más recientes primero, de qué programas y cuántas profes la han hecho."""
    return [ExtraTaskSend(**row) for row in connection.execute(SENDS_QUERY)]


@router.post("/extra-tasks/{send_id}/undo")
def undo_send(
    send_id: int, request: UndoRequest, connection: Connection
) -> TeacherCount:
    """Archiva las tareas de un envío y avisa a las profes en curso que aún no la habían hecho."""
    send = connection.execute(SEND_QUERY, {"send_id": send_id}).fetchone()
    if send is None:
        raise not_found("send_not_found")
    if send["is_undone"]:
        raise conflict("already_undone", "Este envío ya se había deshecho.")
    pending = connection.execute(PENDING_OF_SEND, {"send_id": send_id}).fetchall()
    connection.execute(ARCHIVE_SEND, {"send_id": send_id, "reason": request.reason})
    for task in pending:
        create_news(
            connection,
            [task["case_id"]],
            "archivo",
            f"La tarea «{send['name']}» ya no es necesaria. Motivo: {request.reason}",
            DEMO_STAFF_USER_ID,
            task_id=task["task_id"],
        )
    return TeacherCount(teacher_count=len(pending))
