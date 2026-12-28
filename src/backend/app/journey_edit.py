"""Editing, reordering and deleting what a journey already has (issue #42, priority 2).

Contract: docs/api/contrato-admin.md. A draft can change completely. A published or replaced version
only gets its texts and materials corrected, and which tasks the team validates: teachers already
follow its structure (ADR-010).
Archived items and extra tasks are not part of the journey, so here they do not exist (404).
"""

import psycopg
from fastapi import APIRouter, status

from app.config_schemas import (
    Country,
    CountryUpdate,
    Material,
    MaterialUpdate,
    Phase,
    PhaseOrder,
    PhaseUpdate,
    Program,
    ProgramUpdate,
    Task,
    TaskOrder,
    TaskUpdate,
    VersionTree,
)
from app.database import Connection
from app.errors import api_error
from app.journey_config import (
    COUNTRY_COLUMNS,
    COUNTRY_EXISTS_MESSAGE,
    FINAL_TASK_NOT_VALIDATED_MESSAGE,
    MATERIAL_COLUMNS,
    PROGRAM_EXISTS_MESSAGE,
    conflict,
    ensure_draft,
    fetch_phases,
    fetch_programs,
    is_final_task_validated,
    load_version_tree,
    not_found,
)

router = APIRouter(prefix="/admin", tags=["configuración"])

STRUCTURAL_CHANGE_MESSAGE = (
    "En una versión publicada solo se corrigen textos y materiales, y si la tarea la valida el "
    "equipo. Para cambiar lo demás, crea una versión nueva."
)
DELETE_PUBLISHED_MESSAGE = (
    "En una versión publicada no se elimina: archívalo con un motivo."
)
ORDER_MISMATCH_MESSAGE = (
    "El recorrido ha cambiado mientras lo ordenabas. Vuelve a cargarlo."
)
# Validating or not never sends a teacher back: a task waiting for validation already counts as done.
LIVE_TASK_FIELDS = {"name", "description", "requires_validation"}

# --- Queries ---------------------------------------------------------------------------------

PHASE_QUERY = """
SELECT f.id, f.nombre AS name, v.id AS version_id, v.estado AS version_status
FROM fase f
JOIN programa_version v ON v.id = f.programa_version_id
WHERE f.id = %(id)s AND f.archivado_en IS NULL
"""

TASK_QUERY = """
SELECT t.id, t.nombre AS name, t.descripcion AS description, t.es_hito AS is_milestone,
       t.obligatoria AS is_mandatory, t.requiere_validacion AS requires_validation,
       t.es_final AS is_final, v.id AS version_id, v.estado AS version_status
FROM tarea t
JOIN fase f             ON f.id = t.fase_id
JOIN programa_version v ON v.id = f.programa_version_id
WHERE t.id = %(id)s AND t.profesor_id IS NULL
  AND t.archivado_en IS NULL AND f.archivado_en IS NULL
"""

MATERIAL_QUERY = """
SELECT m.id, m.titulo AS title, m.tipo AS type, m.ruta_gcs AS url, v.estado AS version_status
FROM material m
JOIN tarea t            ON t.id = m.tarea_id
JOIN fase f             ON f.id = t.fase_id
JOIN programa_version v ON v.id = f.programa_version_id
WHERE m.id = %(id)s AND m.archivado_en IS NULL AND t.profesor_id IS NULL
  AND t.archivado_en IS NULL AND f.archivado_en IS NULL
"""

# Editing shares the version (it only waits for a publish in progress) and locks the edited row, so
# two edits at once do not undo each other. Deleting and reordering need the version for themselves.
LOCK_TO_EDIT = "FOR SHARE OF v FOR NO KEY UPDATE OF {row}"
LOCK_VERSION = "FOR UPDATE OF v"

UPDATE_TASK = """
UPDATE tarea
SET nombre = %(name)s, descripcion = %(description)s, es_hito = %(is_milestone)s,
    obligatoria = %(is_mandatory)s, requiere_validacion = %(requires_validation)s,
    es_final = %(is_final)s
WHERE id = %(id)s
"""

UPDATE_MATERIAL = f"""
UPDATE material SET titulo = %(title)s, tipo = %(type)s, ruta_gcs = %(url)s
WHERE id = %(id)s
RETURNING {MATERIAL_COLUMNS}
"""

# Children first: the foreign keys are RESTRICT.
DELETE_PHASE = (
    "DELETE FROM material WHERE tarea_id IN (SELECT id FROM tarea WHERE fase_id = %(id)s)",
    "DELETE FROM tarea WHERE fase_id = %(id)s",
    "DELETE FROM fase WHERE id = %(id)s",
)
DELETE_TASK = (
    "DELETE FROM material WHERE tarea_id = %(id)s",
    "DELETE FROM tarea WHERE id = %(id)s",
)
DELETE_MATERIAL = ("DELETE FROM material WHERE id = %(id)s",)

# Reordering in two steps because the position is unique: first everything moves past the last
# position, then it is numbered 1..n. What is archived stays behind, out of the way.
SHIFT_PHASES = """
UPDATE fase
SET orden = orden + (SELECT max(orden) FROM fase WHERE programa_version_id = %(parent_id)s)
WHERE programa_version_id = %(parent_id)s
"""
SHIFT_TASKS = """
UPDATE tarea
SET orden = orden + (SELECT max(orden) FROM tarea
                     WHERE fase_id = %(parent_id)s AND profesor_id IS NULL)
WHERE fase_id = %(parent_id)s AND profesor_id IS NULL
"""
NUMBER_PHASES = """
UPDATE fase f SET orden = n.position
FROM unnest(%(ids)s::int[]) WITH ORDINALITY AS n(id, position)
WHERE f.id = n.id
"""
NUMBER_TASKS = """
UPDATE tarea t SET orden = n.position
FROM unnest(%(ids)s::int[]) WITH ORDINALITY AS n(id, position)
WHERE t.id = n.id
"""

# --- Helpers ---------------------------------------------------------------------------------


def find_or_404(
    connection: psycopg.Connection, query: str, item_id: int, code: str
) -> dict:
    row = connection.execute(query, {"id": item_id}).fetchone()
    if row is None:
        raise not_found(code)
    return row


def ensure_can_delete(version_status: str) -> None:
    if version_status != "borrador":
        raise conflict("version_not_draft", DELETE_PUBLISHED_MESSAGE)


def ensure_structure_stays(current: dict, changes: dict) -> None:
    has_structural_change = any(
        value != current[field]
        for field, value in changes.items()
        if field not in LIVE_TASK_FIELDS
    )
    if has_structural_change:
        raise conflict("structural_change_published", STRUCTURAL_CHANGE_MESSAGE)


def ensure_same_items(connection: psycopg.Connection, query: str, params: dict) -> None:
    """The new order must bring every live item exactly once."""
    current_ids = [row["id"] for row in connection.execute(query, params).fetchall()]
    if sorted(params["ids"]) != sorted(current_ids):
        raise conflict("order_mismatch", ORDER_MISMATCH_MESSAGE)


def delete_in_order(
    connection: psycopg.Connection, statements: tuple[str, ...], item_id: int
) -> None:
    for statement in statements:
        connection.execute(statement, {"id": item_id})


# --- Countries and programs ------------------------------------------------------------------


@router.patch("/countries/{country_id}")
def update_country(
    country_id: int, changes: CountryUpdate, connection: Connection
) -> Country:
    """Cambia el nombre de un país, o lo activa o desactiva."""
    current = find_or_404(
        connection,
        f"SELECT {COUNTRY_COLUMNS} FROM pais WHERE id = %(id)s FOR NO KEY UPDATE",
        country_id,
        "country_not_found",
    )
    params = {**current, **changes.model_dump(exclude_unset=True)}
    duplicate = connection.execute(
        "SELECT 1 FROM pais WHERE lower(nombre) = lower(%(name)s) AND id <> %(id)s",
        params,
    ).fetchone()
    if duplicate is not None:
        raise conflict("country_exists", COUNTRY_EXISTS_MESSAGE)
    row = connection.execute(
        "UPDATE pais SET nombre = %(name)s, activo = %(is_active)s WHERE id = %(id)s "
        f"RETURNING {COUNTRY_COLUMNS}",
        params,
    ).fetchone()
    return Country(**row)


@router.patch("/programs/{program_id}")
def update_program(
    program_id: int, changes: ProgramUpdate, connection: Connection
) -> Program:
    """Cambia el nombre de un programa."""
    current = find_or_404(
        connection,
        "SELECT id, pais_id AS country_id, nombre AS name FROM programa "
        "WHERE id = %(id)s FOR NO KEY UPDATE",
        program_id,
        "program_not_found",
    )
    params = {**current, **changes.model_dump(exclude_unset=True)}
    duplicate = connection.execute(
        "SELECT 1 FROM programa WHERE pais_id = %(country_id)s "
        "AND lower(nombre) = lower(%(name)s) AND id <> %(id)s",
        params,
    ).fetchone()
    if duplicate is not None:
        raise conflict("program_exists", PROGRAM_EXISTS_MESSAGE)
    connection.execute(
        "UPDATE programa SET nombre = %(name)s WHERE id = %(id)s", params
    )
    return fetch_programs(connection, program_id=program_id)[0]


# --- Phases, tasks and materials: edit -------------------------------------------------------


@router.patch("/phases/{phase_id}")
def update_phase(phase_id: int, changes: PhaseUpdate, connection: Connection) -> Phase:
    """Cambia el nombre de una fase, en cualquier versión."""
    query = PHASE_QUERY + LOCK_TO_EDIT.format(row="f")
    current = find_or_404(connection, query, phase_id, "phase_not_found")
    connection.execute(
        "UPDATE fase SET nombre = %(name)s WHERE id = %(id)s",
        {**current, **changes.model_dump(exclude_unset=True)},
    )
    phases = fetch_phases(connection, current["version_id"])
    return next(phase for phase in phases if phase.id == phase_id)


@router.patch("/tasks/{task_id}")
def update_task(task_id: int, changes: TaskUpdate, connection: Connection) -> Task:
    """Edita una tarea: entera en un borrador; en una publicada, sus textos y si la valida el equipo."""
    query = TASK_QUERY + LOCK_TO_EDIT.format(row="t")
    current = find_or_404(connection, query, task_id, "task_not_found")
    new_values = changes.model_dump(exclude_unset=True)
    if current["version_status"] != "borrador":
        ensure_structure_stays(current, new_values)
    params = {**current, **new_values}
    result = TaskUpdate(**{field: params[field] for field in TaskUpdate.model_fields})
    if not is_final_task_validated(result):
        raise api_error(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "final_task_not_validated",
            FINAL_TASK_NOT_VALIDATED_MESSAGE,
        )
    connection.execute(UPDATE_TASK, params)
    phases = fetch_phases(connection, current["version_id"])
    return next(task for phase in phases for task in phase.tasks if task.id == task_id)


@router.patch("/materials/{material_id}")
def update_material(
    material_id: int, changes: MaterialUpdate, connection: Connection
) -> Material:
    """Corrige un material, en cualquier versión. Solo cambia esa versión y no avisa a las profes."""
    query = MATERIAL_QUERY + LOCK_TO_EDIT.format(row="m")
    current = find_or_404(connection, query, material_id, "material_not_found")
    params = {**current, **changes.model_dump(exclude_unset=True)}
    return Material(**connection.execute(UPDATE_MATERIAL, params).fetchone())


# --- Phases, tasks and materials: delete -----------------------------------------------------


@router.delete("/phases/{phase_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_phase(phase_id: int, connection: Connection) -> None:
    """Elimina una fase de un borrador, con sus tareas y materiales."""
    phase = find_or_404(
        connection, PHASE_QUERY + LOCK_VERSION, phase_id, "phase_not_found"
    )
    ensure_can_delete(phase["version_status"])
    delete_in_order(connection, DELETE_PHASE, phase_id)


@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: int, connection: Connection) -> None:
    """Elimina una tarea de un borrador, con sus materiales."""
    task = find_or_404(connection, TASK_QUERY + LOCK_VERSION, task_id, "task_not_found")
    ensure_can_delete(task["version_status"])
    delete_in_order(connection, DELETE_TASK, task_id)


@router.delete("/materials/{material_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_material(material_id: int, connection: Connection) -> None:
    """Elimina un material de un borrador."""
    material = find_or_404(
        connection, MATERIAL_QUERY + LOCK_VERSION, material_id, "material_not_found"
    )
    ensure_can_delete(material["version_status"])
    delete_in_order(connection, DELETE_MATERIAL, material_id)


# --- Order -----------------------------------------------------------------------------------


@router.put("/versions/{version_id}/phase-order")
def reorder_phases(
    version_id: int, order: PhaseOrder, connection: Connection
) -> VersionTree:
    """Ordena las fases de un borrador. `phaseIds` trae todas, en el orden nuevo."""
    version = find_or_404(
        connection,
        "SELECT estado FROM programa_version WHERE id = %(id)s FOR UPDATE",
        version_id,
        "version_not_found",
    )
    ensure_draft(version["estado"])
    params = {"parent_id": version_id, "ids": order.phase_ids}
    ensure_same_items(
        connection,
        "SELECT id FROM fase WHERE programa_version_id = %(parent_id)s "
        "AND archivado_en IS NULL",
        params,
    )
    connection.execute(SHIFT_PHASES, params)
    connection.execute(NUMBER_PHASES, params)
    return load_version_tree(connection, version_id)


@router.put("/phases/{phase_id}/task-order")
def reorder_tasks(
    phase_id: int, order: TaskOrder, connection: Connection
) -> VersionTree:
    """Ordena las tareas de una fase de un borrador. `taskIds` trae todas, en el orden nuevo."""
    phase = find_or_404(
        connection, PHASE_QUERY + LOCK_VERSION, phase_id, "phase_not_found"
    )
    ensure_draft(phase["version_status"])
    params = {"parent_id": phase_id, "ids": order.task_ids}
    ensure_same_items(
        connection,
        "SELECT id FROM tarea WHERE fase_id = %(parent_id)s "
        "AND archivado_en IS NULL AND profesor_id IS NULL",
        params,
    )
    connection.execute(SHIFT_TASKS, params)
    connection.execute(NUMBER_TASKS, params)
    return load_version_tree(connection, phase["version_id"])
