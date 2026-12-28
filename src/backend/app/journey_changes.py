"""Changing a journey (issue #42, priority 2): archive and unarchive in a version teachers already follow.

Nothing is deleted: what a teacher had done stays in her journey, and what she had not done stops
counting. Every teacher with something pending there gets a piece of news.
"""

from dataclasses import dataclass
from datetime import date
from typing import Annotated

import psycopg
from fastapi import APIRouter
from pydantic import StringConstraints

from app.affected_teachers import fetch_pending_cases, fetch_pending_copies
from app.config_schemas import VersionTree
from app.database import Connection
from app.journey import TeacherCase
from app.journey_config import (
    DEMO_STAFF_USER_ID,
    conflict,
    load_version_tree,
    not_found,
)
from app.journey_data import load_journey_without_pace
from app.news import create_news
from app.schemas import ApiModel, Journey
from app.teachers import Today

router = APIRouter(prefix="/admin", tags=["cambios del recorrido"])

Reason = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
]


class MaterialArchiveRequest(ApiModel):
    reason: Reason


class ArchiveRequest(MaterialArchiveRequest):
    new_final_task_id: int | None = None


class FinalCandidate(ApiModel):
    id: int
    name: str
    phase_id: int
    phase_name: str


class Impact(ApiModel):
    """Who a change would affect, to say it before saving."""

    pending_teachers: int


class TaskImpact(Impact):
    # Done and not validated: they enter or leave the validation queue with requires_validation.
    completed_teachers: int


class RecoveryImpact(Impact):
    # Of those, the ones who get it as an extra task because they had gone past it.
    extra_teachers: int


class ChangeResult(ApiModel):
    version: VersionTree
    notified_teachers: int


OPEN_CASES_OF_VERSION = """
SELECT p.id, p.codigo AS code, pr.nombre AS program, pa.nombre AS country_name, p.estado AS status,
       p.estado_desde AS status_since,
       p.fecha_inicio AS start_date, p.programa_version_id AS version_id
FROM profesor p JOIN programa pr ON pr.id = p.programa_id JOIN pais pa ON pa.id = pr.pais_id
WHERE p.programa_version_id = %(version_id)s AND p.estado IN ('activa', 'pausada')
ORDER BY p.id
"""

# Milestones the team validates, mandatory, still in the journey and that no open case has done.
FINAL_CANDIDATES = """
SELECT t.id, t.nombre AS name, f.id AS phase_id, f.nombre AS phase_name
FROM tarea t JOIN fase f ON f.id = t.fase_id
WHERE f.programa_version_id = %(version_id)s AND t.profesor_id IS NULL
  AND t.archivado_en IS NULL AND f.archivado_en IS NULL
  AND t.es_hito AND t.requiere_validacion AND t.obligatoria AND NOT t.es_final
  AND NOT EXISTS (SELECT 1 FROM progreso g JOIN profesor p ON p.id = g.profesor_id
                  WHERE g.tarea_id = t.id AND g.estado <> 'rechazada'
                    AND p.estado IN ('activa', 'pausada'))
ORDER BY f.orden, t.orden
"""

PENDING_EXTRAS = """
SELECT t.id, t.profesor_id AS case_id
FROM tarea t JOIN profesor p ON p.id = t.profesor_id
LEFT JOIN progreso g ON g.tarea_id = t.id AND g.estado <> 'rechazada'
WHERE t.fase_id = %(phase_id)s AND t.archivado_en IS NULL AND g.id IS NULL
  AND p.estado IN ('activa', 'pausada')
ORDER BY t.id
"""

MOVE_EXTRA = """
UPDATE tarea SET fase_id = %(phase_id)s,
       orden = (SELECT coalesce(max(orden), 0) + 1 FROM tarea
                WHERE fase_id = %(phase_id)s AND profesor_id = %(case_id)s)
WHERE id = %(task_id)s
"""

COPY_AS_EXTRA = """
INSERT INTO tarea (fase_id, nombre, descripcion, orden, es_hito, obligatoria, requiere_validacion,
                   profesor_id, origen_id)
SELECT %(phase_id)s, nombre, descripcion,
       (SELECT coalesce(max(orden), 0) + 1 FROM tarea
        WHERE fase_id = %(phase_id)s AND profesor_id = %(case_id)s),
       es_hito, obligatoria, requiere_validacion, %(case_id)s, coalesce(origen_id, id)
FROM tarea WHERE id = %(task_id)s
RETURNING id
"""

COPY_MATERIALS = """
INSERT INTO material (tarea_id, titulo, tipo, ruta_gcs, subido_por)
SELECT %(new_task_id)s, titulo, tipo, ruta_gcs, subido_por
FROM material WHERE tarea_id = %(task_id)s AND archivado_en IS NULL ORDER BY id
"""

REQUIRED_TASKS = """
SELECT id FROM tarea WHERE id = ANY(%(task_ids)s) AND obligatoria ORDER BY orden
"""

COMPLETED_TEACHERS = """
SELECT count(*) AS total
FROM progreso g JOIN profesor p ON p.id = g.profesor_id
WHERE g.tarea_id = %(task_id)s AND g.estado = 'completada' AND p.estado IN ('activa', 'pausada')
"""

DONE_TASKS = """
SELECT DISTINCT t.id
FROM tarea t
JOIN tarea x    ON x.id = t.id
                OR (x.profesor_id = %(case_id)s AND x.origen_id = coalesce(t.origen_id, t.id))
JOIN progreso g ON g.tarea_id = x.id AND g.profesor_id = %(case_id)s AND g.estado <> 'rechazada'
WHERE t.id = ANY(%(task_ids)s)
"""

NODE_QUERIES = {
    "phase": """
SELECT f.id, f.id AS phase_id, NULL::int AS task_id, f.nombre AS name, f.orden AS phase_order,
       f.archivado_en IS NOT NULL AS is_archived, false AS is_inside_archived_phase,
       v.id AS version_id, v.estado AS version_status
FROM fase f JOIN programa_version v ON v.id = f.programa_version_id
WHERE f.id = %(id)s FOR UPDATE OF v""",
    "task": """
SELECT t.id, f.id AS phase_id, t.id AS task_id, t.nombre AS name, f.orden AS phase_order,
       t.archivado_en IS NOT NULL AS is_archived, f.archivado_en IS NOT NULL AS is_inside_archived_phase,
       v.id AS version_id, v.estado AS version_status
FROM tarea t JOIN fase f ON f.id = t.fase_id JOIN programa_version v ON v.id = f.programa_version_id
WHERE t.id = %(id)s AND t.profesor_id IS NULL FOR UPDATE OF v""",
}
TABLES = {"phase": "fase", "task": "tarea"}
SUBJECTS = {"phase": "La fase", "task": "La tarea"}

MATERIAL_QUERY = """
SELECT m.id, m.tarea_id AS task_id, m.titulo AS title, m.ruta_gcs AS url,
       t.nombre AS task_name, f.id AS phase_id,
       m.archivado_en IS NOT NULL AS is_archived, v.id AS version_id, v.estado AS version_status
FROM material m
JOIN tarea t            ON t.id = m.tarea_id AND t.profesor_id IS NULL AND t.archivado_en IS NULL
JOIN fase f             ON f.id = t.fase_id AND f.archivado_en IS NULL
JOIN programa_version v ON v.id = f.programa_version_id
WHERE m.id = %(id)s FOR UPDATE OF v
"""

# The same link in the extra copies of the task.
MATERIAL_IN_COPIES = """
SELECT id FROM material
WHERE tarea_id = ANY(%(copy_ids)s) AND titulo = %(title)s AND ruta_gcs = %(url)s
"""

# For the copies made while the material was archived: they never got it.
ADD_TO_COPIES_WITHOUT_IT = """
INSERT INTO material (tarea_id, titulo, tipo, ruta_gcs, subido_por)
SELECT c.id, m.titulo, m.tipo, m.ruta_gcs, m.subido_por
FROM material m CROSS JOIN unnest(%(copy_ids)s::int[]) AS c(id)
WHERE m.id = %(id)s
  AND NOT EXISTS (SELECT 1 FROM material x
                  WHERE x.tarea_id = c.id AND x.titulo = m.titulo AND x.ruta_gcs = m.ruta_gcs)
"""


def find_node(connection: psycopg.Connection, kind: str, node_id: int) -> dict:
    node = connection.execute(NODE_QUERIES[kind], {"id": node_id}).fetchone()
    if node is None or node["is_inside_archived_phase"]:
        raise not_found(f"{kind}_not_found")
    ensure_not_draft(node["version_status"])
    return node


def ensure_not_draft(version_status: str) -> None:
    if version_status == "borrador":
        raise conflict("version_is_draft", "En un borrador no se archiva: elimínalo.")


def fetch_final_candidates(
    connection: psycopg.Connection, version_id: int
) -> list[FinalCandidate]:
    rows = connection.execute(FINAL_CANDIDATES, {"version_id": version_id})
    return [FinalCandidate(**row) for row in rows]


def is_inside(node: dict, phase_id: int, task_id: int) -> bool:
    return task_id == node["task_id"] or (
        node["task_id"] is None and phase_id == node["phase_id"]
    )


def replace_final_task(
    connection: psycopg.Connection, node: dict, new_final_task_id: int | None
) -> None:
    """When the final task goes away, the new one is chosen in the same request."""
    final = connection.execute(
        "SELECT t.id, t.fase_id FROM tarea t JOIN fase f ON f.id = t.fase_id "
        "WHERE f.programa_version_id = %(version_id)s AND t.es_final",
        node,
    ).fetchone()
    if final is None or not is_inside(node, final["fase_id"], final["id"]):
        return
    if new_final_task_id is None:
        raise conflict(
            "new_final_task_required",
            "Esta es la tarea final del recorrido. Elige cuál será la nueva antes de archivarla.",
        )
    candidates = {
        c.id
        for c in fetch_final_candidates(connection, node["version_id"])
        if not is_inside(node, c.phase_id, c.id)
    }
    if new_final_task_id not in candidates:
        raise conflict(
            "invalid_final_task",
            "Esa tarea no puede ser la final: tiene que ser un hito obligatorio que valide el "
            "equipo y que ninguna profe en curso haya hecho.",
        )
    connection.execute(
        "UPDATE tarea SET es_final = (id = %(new)s) WHERE id IN (%(old)s, %(new)s)",
        {"old": final["id"], "new": new_final_task_id},
    )


def ensure_phase_keeps_a_task(connection: psycopg.Connection, node: dict) -> None:
    other = connection.execute(
        "SELECT 1 FROM tarea WHERE fase_id = %(phase_id)s AND id <> %(task_id)s "
        "AND profesor_id IS NULL AND archivado_en IS NULL",
        node,
    ).fetchone()
    if other is None:
        raise conflict(
            "last_task_in_phase",
            "Es la única tarea de la fase: archiva la fase entera.",
        )


def fetch_open_cases(
    connection: psycopg.Connection, version_id: int
) -> dict[int, TeacherCase]:
    rows = connection.execute(OPEN_CASES_OF_VERSION, {"version_id": version_id})
    return {row["id"]: TeacherCase(**row) for row in rows.fetchall()}


def move_pending_extras(
    connection: psycopg.Connection, node: dict, today: date
) -> None:
    """Her extra tasks are hers: they follow her to the phase she moves on to."""
    extras = connection.execute(PENDING_EXTRAS, node).fetchall()
    cases = fetch_open_cases(connection, node["version_id"]) if extras else {}
    for extra in extras:
        journey = load_journey_without_pace(connection, cases[extra["case_id"]], today)
        if journey.current_phase_id is not None:
            params = {
                "phase_id": journey.current_phase_id,
                "case_id": extra["case_id"],
                "task_id": extra["id"],
            }
            connection.execute(MOVE_EXTRA, params)


def set_archived(
    connection: psycopg.Connection, table: str, ids: list[int], reason: str | None
) -> None:
    connection.execute(
        f"UPDATE {table} SET archivado_en = CASE WHEN %(reason)s::text IS NULL THEN NULL ELSE now() END, "
        "motivo_archivo = %(reason)s WHERE id = ANY(%(ids)s)",
        {"ids": ids, "reason": reason},
    )


def tasks_of(connection: psycopg.Connection, node: dict) -> list[int]:
    if node["task_id"] is not None:
        return [node["task_id"]]
    rows = connection.execute(
        "SELECT id FROM tarea WHERE fase_id = %(phase_id)s AND profesor_id IS NULL "
        "AND archivado_en IS NULL ORDER BY orden",
        node,
    )
    return [row["id"] for row in rows.fetchall()]


def announce(
    connection: psycopg.Connection,
    kind: str,
    node: dict,
    case_ids: list[int],
    reason: str | None,
) -> ChangeResult:
    """Tells the affected teachers. With a reason it was archived; without one, it is back."""
    subject = f"{SUBJECTS[kind]} «{node['name']}»"
    create_news(
        connection,
        case_ids,
        "archivo" if reason else "alta",
        f"{subject} ya no es necesaria. Motivo: {reason}"
        if reason
        else f"{subject} vuelve a ser necesaria.",
        DEMO_STAFF_USER_ID,
        phase_id=node["phase_id"] if kind == "phase" else None,
        task_id=node["task_id"],
    )
    return ChangeResult(
        version=load_version_tree(connection, node["version_id"]),
        notified_teachers=len(case_ids),
    )


def archive(
    connection: psycopg.Connection,
    kind: str,
    node_id: int,
    request: ArchiveRequest,
    today: date,
) -> ChangeResult:
    node = find_node(connection, kind, node_id)
    if node["is_archived"]:
        raise conflict("already_archived", "Ya estaba archivada.")
    replace_final_task(connection, node, request.new_final_task_id)
    if kind == "task":
        ensure_phase_keeps_a_task(connection, node)
    # Read before archiving: afterwards nothing here would be pending.
    affected = fetch_pending_cases(connection, node["phase_id"], node["task_id"])
    copies = fetch_pending_copies(connection, tasks_of(connection, node))
    set_archived(connection, TABLES[kind], [node_id], request.reason)
    set_archived(connection, "tarea", [copy["id"] for copy in copies], request.reason)
    if kind == "phase":
        move_pending_extras(connection, node, today)
    return announce(connection, kind, node, affected, request.reason)


def has_gone_past(journey: Journey, phase_order: int) -> bool:
    current = next(
        (p for p in journey.phases if p.id == journey.current_phase_id), None
    )
    return current is not None and current.order > phase_order


def give_back_as_extra(
    connection: psycopg.Connection, case: TeacherCase, phase_id: int, task_id: int
) -> None:
    """Her copy of the task in her current phase; if she already had one, the same one again."""
    params = {"phase_id": phase_id, "case_id": case.id, "task_id": task_id}
    copy_id = next(
        (
            copy["id"]
            for copy in fetch_pending_copies(connection, [task_id])
            if copy["case_id"] == case.id
        ),
        None,
    )
    if copy_id is not None:
        set_archived(connection, "tarea", [copy_id], None)
        connection.execute(MOVE_EXTRA, params | {"task_id": copy_id})
        return
    new_task_id = connection.execute(COPY_AS_EXTRA, params).fetchone()["id"]
    connection.execute(COPY_MATERIALS, {"new_task_id": new_task_id, "task_id": task_id})


def fetch_done_tasks(
    connection: psycopg.Connection, case: TeacherCase, task_ids: list[int]
) -> set[int]:
    """Which of these tasks she has done, herself or through her extra copy."""
    rows = connection.execute(DONE_TASKS, {"case_id": case.id, "task_ids": task_ids})
    return {row["id"] for row in rows}


@dataclass(frozen=True)
class Recovery:
    affected: list[int]
    # What each teacher who had gone past it gets as extra tasks, in her current phase.
    extras: list[tuple[TeacherCase, int, list[int]]]


def plan_recovery(connection: psycopg.Connection, node: dict, today: date) -> Recovery:
    """Who gets it back and how. Read before the change: afterwards the phase would count again."""
    affected = fetch_pending_cases(connection, node["phase_id"], node["task_id"])
    params = {"task_ids": tasks_of(connection, node)}
    required = [row["id"] for row in connection.execute(REQUIRED_TASKS, params)]
    extras = []
    for case in fetch_open_cases(connection, node["version_id"]).values():
        if case.id not in affected:
            continue
        journey = load_journey_without_pace(connection, case, today)
        if not has_gone_past(journey, node["phase_order"]):
            continue
        done = fetch_done_tasks(connection, case, required)
        missing = [task_id for task_id in required if task_id not in done]
        if missing:
            extras.append((case, journey.current_phase_id, missing))
        else:  # Only optional work, from a phase she has left behind.
            affected.remove(case.id)
    return Recovery(affected, extras)


def find_archived_node(connection: psycopg.Connection, kind: str, node_id: int) -> dict:
    node = find_node(connection, kind, node_id)
    if not node["is_archived"]:
        raise conflict("not_archived", "No estaba archivada.")
    return node


def get_recovery_impact(
    connection: psycopg.Connection, kind: str, node_id: int, today: date
) -> RecoveryImpact:
    node = find_archived_node(connection, kind, node_id)
    recovery = plan_recovery(connection, node, today)
    return RecoveryImpact(
        pending_teachers=len(recovery.affected), extra_teachers=len(recovery.extras)
    )


def unarchive(
    connection: psycopg.Connection, kind: str, node_id: int, today: date
) -> ChangeResult:
    node = find_archived_node(connection, kind, node_id)
    recovery = plan_recovery(connection, node, today)
    set_archived(connection, TABLES[kind], [node_id], None)
    for case, current_phase_id, task_ids in recovery.extras:
        for task_id in task_ids:
            give_back_as_extra(connection, case, current_phase_id, task_id)
    return announce(connection, kind, node, recovery.affected, None)


def set_material_archived(
    connection: psycopg.Connection, material_id: int, reason: str | None
) -> ChangeResult:
    """Archives a material (with a reason) or brings it back (without one). Only the latter creates news."""
    material = connection.execute(MATERIAL_QUERY, {"id": material_id}).fetchone()
    if material is None:
        raise not_found("material_not_found")
    ensure_not_draft(material["version_status"])
    if reason and material["is_archived"]:
        raise conflict("already_archived", "Ya estaba archivado.")
    if not reason and not material["is_archived"]:
        raise conflict("not_archived", "No estaba archivado.")
    copies = fetch_pending_copies(connection, [material["task_id"]])
    params = material | {"copy_ids": [copy["id"] for copy in copies]}
    in_copies = connection.execute(MATERIAL_IN_COPIES, params).fetchall()
    ids = [material_id, *(row["id"] for row in in_copies)]
    set_archived(connection, "material", ids, reason)
    notified: list[int] = []
    if reason is None:
        connection.execute(ADD_TO_COPIES_WITHOUT_IT, params)
        notified = announce_recovered_material(connection, material)
    return ChangeResult(
        version=load_version_tree(connection, material["version_id"]),
        notified_teachers=len(notified),
    )


def announce_recovered_material(
    connection: psycopg.Connection, material: dict
) -> list[int]:
    """Tells the same teachers as a new material: those who have not done the task."""
    case_ids = fetch_pending_cases(
        connection, material["phase_id"], material["task_id"]
    )
    create_news(
        connection,
        case_ids,
        "alta",
        f"El material «{material['title']}» de «{material['task_name']}» vuelve a estar disponible.",
        DEMO_STAFF_USER_ID,
        task_id=material["task_id"],
    )
    return case_ids


@router.get("/versions/{version_id}/final-task-candidates")
def list_final_candidates(
    version_id: int, connection: Connection
) -> list[FinalCandidate]:
    """Tareas que pueden pasar a ser la final: hitos obligatorios validados que nadie en curso ha hecho."""
    return fetch_final_candidates(connection, version_id)


@router.get("/phases/{phase_id}/impact")
def get_phase_impact(phase_id: int, connection: Connection) -> Impact:
    """A cuántas profes se avisaría al archivar esta fase."""
    node = find_node(connection, "phase", phase_id)
    pending = fetch_pending_cases(connection, node["phase_id"], None)
    return Impact(pending_teachers=len(pending))


@router.get("/tasks/{task_id}/impact")
def get_task_impact(task_id: int, connection: Connection) -> TaskImpact:
    """A cuántas profes se avisaría al archivarla, y cuántas la tienen hecha y sin validar."""
    node = find_node(connection, "task", task_id)
    pending = fetch_pending_cases(connection, node["phase_id"], task_id)
    completed = connection.execute(COMPLETED_TEACHERS, node).fetchone()["total"]
    return TaskImpact(pending_teachers=len(pending), completed_teachers=completed)


@router.post("/phases/{phase_id}/archive")
def archive_phase(
    phase_id: int, request: ArchiveRequest, connection: Connection, today: Today
) -> ChangeResult:
    """Archiva una fase con motivo y avisa a las profes que aún tenían algo pendiente en ella."""
    return archive(connection, "phase", phase_id, request, today)


@router.post("/tasks/{task_id}/archive")
def archive_task(
    task_id: int, request: ArchiveRequest, connection: Connection, today: Today
) -> ChangeResult:
    """Archiva una tarea con motivo y avisa a las profes que aún no la habían hecho."""
    return archive(connection, "task", task_id, request, today)


@router.get("/phases/{phase_id}/recovery-impact")
def get_phase_recovery_impact(
    phase_id: int, connection: Connection, today: Today
) -> RecoveryImpact:
    """A cuántas profes se avisaría al recuperar esta fase, y a cuántas les llegaría como extra."""
    return get_recovery_impact(connection, "phase", phase_id, today)


@router.get("/tasks/{task_id}/recovery-impact")
def get_task_recovery_impact(
    task_id: int, connection: Connection, today: Today
) -> RecoveryImpact:
    """A cuántas profes se avisaría al recuperar esta tarea, y a cuántas les llegaría como extra."""
    return get_recovery_impact(connection, "task", task_id, today)


@router.post("/phases/{phase_id}/unarchive")
def unarchive_phase(
    phase_id: int, connection: Connection, today: Today
) -> ChangeResult:
    """Recupera una fase; a quien ya la había pasado, lo obligatorio le llega como extraordinario."""
    return unarchive(connection, "phase", phase_id, today)


@router.post("/tasks/{task_id}/unarchive")
def unarchive_task(task_id: int, connection: Connection, today: Today) -> ChangeResult:
    """Recupera una tarea; si es obligatoria, a quien ya pasó de fase le llega como extraordinaria."""
    return unarchive(connection, "task", task_id, today)


@router.post("/materials/{material_id}/archive")
def archive_material(
    material_id: int, request: MaterialArchiveRequest, connection: Connection
) -> ChangeResult:
    """Archiva un material con motivo: las profes dejan de verlo, sin novedad."""
    return set_material_archived(connection, material_id, request.reason)


@router.post("/materials/{material_id}/unarchive")
def unarchive_material(material_id: int, connection: Connection) -> ChangeResult:
    """Recupera un material archivado y avisa a las profes que aún no han hecho la tarea."""
    return set_material_archived(connection, material_id, None)
