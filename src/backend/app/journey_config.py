"""Journey configuration (issue #42, priority 1): countries, programs, versions and publishing.

Contract: docs/api/contrato-admin.md. Model: db/schema.sql and ADR-010 (journey versions).
Archived phases, tasks and materials no longer belong to the journey: they never count for
the publish rule nor for the version summaries. Extra tasks (tarea.profesor_id) are not part of a version.
"""

from typing import Annotated

import psycopg
from fastapi import APIRouter, HTTPException, Query, status

from app.affected_teachers import fetch_pending_cases, fetch_pending_copies
from app.config_schemas import (
    Country,
    CountryCreate,
    Material,
    MaterialCreate,
    Phase,
    PhaseCreate,
    Problem,
    Program,
    ProgramCreate,
    Task,
    TaskCreate,
    TaskUpdate,
    VersionSummary,
    VersionTree,
)
from app.database import Connection
from app.errors import api_error
from app.news import create_news

router = APIRouter(prefix="/admin", tags=["configuración"])

# No login until 20/01: every material is uploaded by the demo staff user of the seed.
DEMO_STAFF_USER_ID = 1
NOT_FOUND_MESSAGE = "No encontrado."
COUNTRY_EXISTS_MESSAGE = "Ya existe un país con ese código o nombre."
PROGRAM_EXISTS_MESSAGE = "Ya existe un programa con ese nombre en este país."
NOT_DRAFT_MESSAGE = (
    "No se puede cambiar una versión publicada: las profes ya la siguen. "
    "Crea una versión nueva para hacer cambios."
)
ALREADY_PUBLISHED_MESSAGE = (
    "Esta versión ya está publicada. Para cambiarla, crea una versión nueva."
)
REPLACED_MESSAGE = (
    "Esta versión ya no está en uso: la sustituyó otra. "
    "Para cambiar el recorrido, crea una versión nueva."
)
DRAFT_EXISTS_MESSAGE = "Este programa ya tiene una versión en borrador. Termínala y publícala antes de crear otra."
PROGRAM_RETIRED_MESSAGE = (
    "Este programa está retirado: reactívalo antes de copiarlo o publicarlo."
)
FINAL_TASK_NOT_VALIDATED_MESSAGE = (
    "La tarea final del recorrido es la que confirma que la profe ha empezado a trabajar, "
    'así que tiene que validarla el equipo. Marca las casillas "Hito" y "La valida el equipo" '
    "en esta tarea para que el recorrido quede bien configurado y se pueda publicar."
)

# --- Publish rule (no database: tested on its own) --------------------------------------


def publish_issues(phases: list[Phase]) -> list[Problem]:
    """Everything that stops a draft from being published; an empty list means it can be published."""
    live_phases = [phase for phase in phases if phase.archived_at is None]
    if not live_phases:
        return [
            Problem(code="no_phases", message="El programa necesita al menos una fase.")
        ]
    issues = [
        Problem(
            code="empty_phase",
            message=f'La fase "{phase.name}" no tiene tareas. Añade al menos una antes de publicar.',
        )
        for phase in live_phases
        if not live_tasks(phase)
    ]
    final_tasks = [
        task for phase in live_phases for task in live_tasks(phase) if task.is_final
    ]
    if not final_tasks:
        issues.append(
            Problem(
                code="missing_final_task",
                message=(
                    "Falta la tarea final del recorrido: es la última del proceso y confirma que "
                    'la profe ha empezado a trabajar (por ejemplo, "Empieza a trabajar"). '
                    "Márcala antes de publicar."
                ),
            )
        )
    if len(final_tasks) > 1:
        names = ", ".join(f'"{task.name}"' for task in final_tasks)
        issues.append(
            Problem(
                code="multiple_final_tasks",
                message=(
                    f"El recorrido solo puede tener una tarea final y hay {len(final_tasks)} "
                    f"({names}). Deja marcada solo la que cierra el proceso."
                ),
            )
        )
    return issues


def live_tasks(phase: Phase) -> list[Task]:
    return [task for task in phase.tasks if task.archived_at is None]


def is_final_task_validated(task: TaskCreate | TaskUpdate) -> bool:
    """The final task confirms she started working, so it must be a milestone the team validates."""
    return not task.is_final or (task.is_milestone and task.requires_validation)


# --- Queries ---------------------------------------------------------------------------------

COUNTRY_COLUMNS = "id, codigo AS code, nombre AS name, activo AS is_active"

PROGRAMS_QUERY = """
SELECT pr.id, pr.pais_id AS country_id, pa.nombre AS country_name, pr.nombre AS name,
       pr.activo AS is_active
FROM programa pr
JOIN pais pa ON pa.id = pr.pais_id
WHERE (%(country_id)s::int IS NULL OR pr.pais_id = %(country_id)s)
  AND (%(program_id)s::int IS NULL OR pr.id = %(program_id)s)
ORDER BY pa.nombre, pr.id
"""

# Counts leave out what is archived (or inside an archived phase) and extra tasks.
VERSIONS_QUERY = """
SELECT v.id, v.programa_id AS program_id, v.numero AS number, v.estado AS status,
       v.publicada_en AS published_at,
       (SELECT count(*) FROM fase f
        WHERE f.programa_version_id = v.id AND f.archivado_en IS NULL) AS phase_count,
       (SELECT count(*) FROM tarea t JOIN fase f ON f.id = t.fase_id
        WHERE f.programa_version_id = v.id AND f.archivado_en IS NULL
          AND t.archivado_en IS NULL AND t.profesor_id IS NULL) AS task_count
FROM programa_version v
WHERE v.programa_id = ANY(%(program_ids)s)
ORDER BY v.programa_id, v.numero
"""

VERSION_QUERY = """
SELECT v.id, v.programa_id AS program_id, pr.nombre AS program_name, pa.nombre AS country_name,
       pr.activo AS is_program_active, v.numero AS number, v.estado AS status,
       v.publicada_en AS published_at
FROM programa_version v
JOIN programa pr ON pr.id = v.programa_id
JOIN pais pa     ON pa.id = pr.pais_id
WHERE v.id = %(version_id)s
"""

PHASES_QUERY = """
SELECT id, nombre AS name, orden AS "order", archivado_en AS archived_at,
       motivo_archivo AS archive_reason
FROM fase
WHERE programa_version_id = %(version_id)s
ORDER BY orden
"""

# A task is new when the version is not the first one and it was not copied from the previous one.
TASKS_QUERY = """
SELECT t.id, t.fase_id AS phase_id, t.nombre AS name, t.descripcion AS description,
       t.orden AS "order", t.es_hito AS is_milestone, t.obligatoria AS is_mandatory,
       t.requiere_validacion AS requires_validation, t.es_final AS is_final,
       t.archivado_en AS archived_at, t.motivo_archivo AS archive_reason,
       (v.numero > 1 AND t.origen_id IS NULL) AS is_new
FROM tarea t
JOIN fase f             ON f.id = t.fase_id
JOIN programa_version v ON v.id = f.programa_version_id
WHERE f.programa_version_id = %(version_id)s AND t.profesor_id IS NULL
ORDER BY f.orden, t.orden
"""

MATERIAL_COLUMNS = (
    "id, tarea_id AS task_id, titulo AS title, tipo AS type, ruta_gcs AS url, "
    "archivado_en AS archived_at, motivo_archivo AS archive_reason"
)

# The version a live phase or task belongs to. FOR SHARE waits for a publish in progress
# (it locks the version FOR UPDATE), so nothing can slip into a version while it is published.
PHASE_VERSION_QUERY = """
SELECT f.id, v.id AS version_id, v.estado AS version_status
FROM fase f JOIN programa_version v ON v.id = f.programa_version_id
WHERE f.id = %(id)s AND f.archivado_en IS NULL
FOR SHARE OF v
"""

TASK_VERSION_QUERY = """
SELECT t.id, t.nombre AS name, f.id AS phase_id, v.id AS version_id, v.estado AS version_status
FROM tarea t
JOIN fase f             ON f.id = t.fase_id
JOIN programa_version v ON v.id = f.programa_version_id
WHERE t.id = %(id)s AND t.profesor_id IS NULL
  AND t.archivado_en IS NULL AND f.archivado_en IS NULL
FOR SHARE OF v
"""

INSERT_PHASE = """
INSERT INTO fase (programa_version_id, nombre, orden)
VALUES (%(version_id)s, %(name)s, %(order)s)
RETURNING id, nombre AS name, orden AS "order", archivado_en AS archived_at
"""

INSERT_TASK = """
INSERT INTO tarea (fase_id, nombre, descripcion, orden, es_hito, obligatoria, requiere_validacion,
                   es_final)
VALUES (%(phase_id)s, %(name)s, %(description)s, %(order)s, %(is_milestone)s, %(is_mandatory)s,
        %(requires_validation)s, %(is_final)s)
RETURNING id
"""

INSERT_MATERIAL = f"""
INSERT INTO material (tarea_id, titulo, tipo, ruta_gcs, subido_por)
VALUES (%(task_id)s, %(title)s, %(type)s, %(url)s, %(uploaded_by)s)
RETURNING {MATERIAL_COLUMNS}
"""

# Phases match by order (unique in the version), tasks by order within the phase.
COPY_PHASES = """
INSERT INTO fase (programa_version_id, nombre, orden)
SELECT %(new_id)s, nombre, orden FROM fase
WHERE programa_version_id = %(source_id)s AND archivado_en IS NULL
"""

COPY_TASKS = """
INSERT INTO tarea (fase_id, nombre, descripcion, orden, es_hito, obligatoria, requiere_validacion,
                   es_final, origen_id)
SELECT nf.id, t.nombre, t.descripcion, t.orden, t.es_hito, t.obligatoria, t.requiere_validacion,
       t.es_final, CASE WHEN %(keeps_origin)s THEN coalesce(t.origen_id, t.id) END
FROM tarea t
JOIN fase f  ON f.id = t.fase_id AND f.programa_version_id = %(source_id)s AND f.archivado_en IS NULL
JOIN fase nf ON nf.programa_version_id = %(new_id)s AND nf.orden = f.orden
WHERE t.profesor_id IS NULL AND t.archivado_en IS NULL
"""

COPY_MATERIALS = """
INSERT INTO material (tarea_id, titulo, tipo, ruta_gcs, subido_por)
SELECT nt.id, m.titulo, m.tipo, m.ruta_gcs, m.subido_por
FROM material m
JOIN tarea t  ON t.id = m.tarea_id AND t.profesor_id IS NULL AND t.archivado_en IS NULL
JOIN fase f   ON f.id = t.fase_id AND f.programa_version_id = %(source_id)s AND f.archivado_en IS NULL
JOIN fase nf  ON nf.programa_version_id = %(new_id)s AND nf.orden = f.orden
JOIN tarea nt ON nt.fase_id = nf.id AND nt.orden = t.orden AND nt.profesor_id IS NULL
WHERE m.archivado_en IS NULL
ORDER BY m.id
"""

# The program is locked so two requests cannot create a draft at once, and the source so its
# content cannot change while it is copied.
COPY_SOURCE_QUERY = """
SELECT v.id AS version_id, pr.id AS program_id, pr.activo AS is_active
FROM programa_version v JOIN programa pr ON pr.id = v.programa_id
WHERE v.id = %(version_id)s
FOR UPDATE OF pr FOR SHARE OF v
"""

PROGRAM_QUERY = (
    "SELECT activo AS is_active FROM programa WHERE id = %(program_id)s FOR UPDATE"
)

REPLACE_PUBLISHED = """
UPDATE programa_version SET estado = 'reemplazada'
WHERE programa_id = %(program_id)s AND estado = 'publicada'
"""

PUBLISH = """
UPDATE programa_version SET estado = 'publicada', publicada_en = now() WHERE id = %(version_id)s
"""

# --- Helpers ---------------------------------------------------------------------------------


def not_found(code: str) -> Exception:
    return api_error(status.HTTP_404_NOT_FOUND, code, NOT_FOUND_MESSAGE)


def conflict(code: str, message: str) -> Exception:
    return api_error(status.HTTP_409_CONFLICT, code, message)


def fetch_programs(
    connection: psycopg.Connection,
    country_id: int | None = None,
    program_id: int | None = None,
) -> list[Program]:
    params = {"country_id": country_id, "program_id": program_id}
    rows = connection.execute(PROGRAMS_QUERY, params).fetchall()
    versions = fetch_versions(connection, [row["id"] for row in rows])
    return [to_program(row, versions.get(row["id"], [])) for row in rows]


def fetch_versions(
    connection: psycopg.Connection, program_ids: list[int]
) -> dict[int, list[VersionSummary]]:
    by_program: dict[int, list[VersionSummary]] = {}
    for row in connection.execute(
        VERSIONS_QUERY, {"program_ids": program_ids}
    ).fetchall():
        by_program.setdefault(row["program_id"], []).append(VersionSummary(**row))
    return by_program


def to_program(row: dict, versions: list[VersionSummary]) -> Program:
    def version_id_with(version_status: str) -> int | None:
        return next((v.id for v in versions if v.status == version_status), None)

    return Program(
        **row,
        draft_version_id=version_id_with("borrador"),
        published_version_id=version_id_with("publicada"),
        versions=versions,
    )


def fetch_phases(connection: psycopg.Connection, version_id: int) -> list[Phase]:
    phases = [
        Phase(**row)
        for row in connection.execute(
            PHASES_QUERY, {"version_id": version_id}
        ).fetchall()
    ]
    tasks = connection.execute(TASKS_QUERY, {"version_id": version_id}).fetchall()
    materials = fetch_materials(connection, [task["id"] for task in tasks])
    by_phase = {phase.id: phase for phase in phases}
    for row in tasks:
        task = Task(**row, materials=materials.get(row["id"], []))
        by_phase[row["phase_id"]].tasks.append(task)
    return phases


def fetch_materials(
    connection: psycopg.Connection, task_ids: list[int]
) -> dict[int, list[Material]]:
    query = f"SELECT {MATERIAL_COLUMNS} FROM material WHERE tarea_id = ANY(%(task_ids)s) ORDER BY id"
    by_task: dict[int, list[Material]] = {}
    for row in connection.execute(query, {"task_ids": task_ids}).fetchall():
        by_task.setdefault(row["task_id"], []).append(Material(**row))
    return by_task


def load_version_tree(connection: psycopg.Connection, version_id: int) -> VersionTree:
    version = connection.execute(VERSION_QUERY, {"version_id": version_id}).fetchone()
    if version is None:
        raise not_found("version_not_found")
    phases = fetch_phases(connection, version_id)
    versions = fetch_versions(connection, [version["program_id"]])[
        version["program_id"]
    ]
    is_draft = version["status"] == "borrador"
    return VersionTree(
        **version,
        phases=phases,
        versions=versions,
        publish_issues=publish_issues(phases) if is_draft else [],
    )


def find_live_parent(
    connection: psycopg.Connection, query: str, parent_id: int, code: str
) -> dict:
    """The phase or task to add to, not archived."""
    parent = connection.execute(query, {"id": parent_id}).fetchone()
    if parent is None:
        raise not_found(code)
    return parent


def find_draft_parent(
    connection: psycopg.Connection, query: str, parent_id: int, code: str
) -> dict:
    """Like find_live_parent, and its version still a draft."""
    parent = find_live_parent(connection, query, parent_id, code)
    ensure_draft(parent["version_status"])
    return parent


def ensure_draft(version_status: str) -> None:
    if version_status != "borrador":
        raise conflict("version_not_draft", NOT_DRAFT_MESSAGE)


def ensure_order_is_free(
    connection: psycopg.Connection, query: str, params: dict, kind: str
) -> None:
    if connection.execute(query, params).fetchone() is not None:
        raise conflict(
            "order_taken", f"Ya hay una {kind} en la posición {params['order']}."
        )


def find_copy_source(connection: psycopg.Connection, version_id: int) -> dict:
    source = connection.execute(
        COPY_SOURCE_QUERY, {"version_id": version_id}
    ).fetchone()
    if source is None:
        raise not_found("version_not_found")
    ensure_program_is_active(source["is_active"])
    return source


def ensure_program_is_active(is_active: bool) -> None:
    if not is_active:
        raise conflict("program_retired", PROGRAM_RETIRED_MESSAGE)


def create_draft(connection: psycopg.Connection, program_id: int) -> int:
    """Empty draft with the next number. The caller has locked the program."""
    params = {"program_id": program_id}
    versions = connection.execute(
        "SELECT coalesce(max(numero), 0) AS last, "
        "coalesce(bool_or(estado = 'borrador'), false) AS has_draft "
        "FROM programa_version WHERE programa_id = %(program_id)s",
        params,
    ).fetchone()
    if versions["has_draft"]:
        raise conflict("draft_exists", DRAFT_EXISTS_MESSAGE)
    return connection.execute(
        "INSERT INTO programa_version (programa_id, numero) "
        "VALUES (%(program_id)s, %(number)s) RETURNING id",
        {**params, "number": versions["last"] + 1},
    ).fetchone()["id"]


def copy_structure(
    connection: psycopg.Connection, source_id: int, new_id: int, keeps_origin: bool
) -> None:
    """Phases, tasks and materials, without extra tasks nor anything archived."""
    params = {"source_id": source_id, "new_id": new_id, "keeps_origin": keeps_origin}
    for query in (COPY_PHASES, COPY_TASKS, COPY_MATERIALS):
        connection.execute(query, params)


# --- Countries -------------------------------------------------------------------------------


@router.get("/countries")
def list_countries(connection: Connection) -> list[Country]:
    """Países, ordenados por nombre."""
    rows = connection.execute(
        f"SELECT {COUNTRY_COLUMNS} FROM pais ORDER BY nombre"
    ).fetchall()
    return [Country(**row) for row in rows]


@router.post("/countries", status_code=status.HTTP_201_CREATED)
def create_country(country: CountryCreate, connection: Connection) -> Country:
    """Alta de un país (código ISO de 2 letras, se guarda en mayúsculas)."""
    duplicate = connection.execute(
        "SELECT 1 FROM pais WHERE codigo = %(code)s OR lower(nombre) = lower(%(name)s)",
        country.model_dump(),
    ).fetchone()
    if duplicate is not None:
        raise conflict("country_exists", COUNTRY_EXISTS_MESSAGE)
    row = connection.execute(
        f"INSERT INTO pais (codigo, nombre) VALUES (%(code)s, %(name)s) RETURNING {COUNTRY_COLUMNS}",
        country.model_dump(),
    ).fetchone()
    return Country(**row)


# --- Programs --------------------------------------------------------------------------------


@router.get("/programs")
def list_programs(
    connection: Connection,
    country_id: Annotated[int | None, Query(alias="countryId")] = None,
) -> list[Program]:
    """Programas con sus versiones (filtro opcional `?countryId=`)."""
    return fetch_programs(connection, country_id=country_id)


@router.post("/programs", status_code=status.HTTP_201_CREATED)
def create_program(program: ProgramCreate, connection: Connection) -> Program:
    """Crea un programa con su versión 1 en borrador: vacía o copia de otra (`copyFromVersionId`)."""
    country = connection.execute(
        "SELECT activo FROM pais WHERE id = %(country_id)s", program.model_dump()
    ).fetchone()
    if country is None:
        raise not_found("country_not_found")
    if not country["activo"]:
        raise conflict(
            "country_inactive",
            "Este país está desactivado: actívalo antes de crear programas.",
        )
    duplicate = connection.execute(
        "SELECT 1 FROM programa WHERE pais_id = %(country_id)s AND lower(nombre) = lower(%(name)s)",
        program.model_dump(),
    ).fetchone()
    if duplicate is not None:
        raise conflict("program_exists", PROGRAM_EXISTS_MESSAGE)
    source_id = program.copy_from_version_id
    if source_id is not None:
        find_copy_source(connection, source_id)
    program_id = connection.execute(
        "INSERT INTO programa (pais_id, nombre) VALUES (%(country_id)s, %(name)s) RETURNING id",
        program.model_dump(),
    ).fetchone()["id"]
    draft_id = create_draft(connection, program_id)
    if source_id is not None:
        # Another program's journey: its tasks do not share statistics with the original ones.
        copy_structure(connection, source_id, draft_id, keeps_origin=False)
    return fetch_programs(connection, program_id=program_id)[0]


@router.post("/programs/{program_id}/versions", status_code=status.HTTP_201_CREATED)
def create_empty_version(program_id: int, connection: Connection) -> VersionTree:
    """Borrador nuevo y vacío, para no partir de una copia."""
    ensure_program_is_active(find_program(connection, program_id)["is_active"])
    return load_version_tree(connection, create_draft(connection, program_id))


@router.post("/programs/{program_id}/retire")
def retire_program(program_id: int, connection: Connection) -> Program:
    """Retira un programa: no se copia ni se publica. Las profes en curso siguen hasta terminar."""
    if not find_program(connection, program_id)["is_active"]:
        raise conflict("already_retired", "Este programa ya está retirado.")
    return set_program_active(connection, program_id, is_active=False)


@router.post("/programs/{program_id}/reactivate")
def reactivate_program(program_id: int, connection: Connection) -> Program:
    """Vuelve a ofrecer un programa retirado."""
    if find_program(connection, program_id)["is_active"]:
        raise conflict("not_retired", "Este programa no está retirado.")
    return set_program_active(connection, program_id, is_active=True)


def find_program(connection: psycopg.Connection, program_id: int) -> dict:
    program = connection.execute(PROGRAM_QUERY, {"program_id": program_id}).fetchone()
    if program is None:
        raise not_found("program_not_found")
    return program


def set_program_active(
    connection: psycopg.Connection, program_id: int, is_active: bool
) -> Program:
    connection.execute(
        "UPDATE programa SET activo = %(is_active)s WHERE id = %(program_id)s",
        {"program_id": program_id, "is_active": is_active},
    )
    return fetch_programs(connection, program_id=program_id)[0]


# --- Versions --------------------------------------------------------------------------------


@router.get("/versions/{version_id}")
def get_version(version_id: int, connection: Connection) -> VersionTree:
    """Árbol de una versión: fases, tareas y materiales, y lo que impide publicarla."""
    return load_version_tree(connection, version_id)


@router.post("/versions/{version_id}/phases", status_code=status.HTTP_201_CREATED)
def add_phase(version_id: int, phase: PhaseCreate, connection: Connection) -> Phase:
    """Añade una fase a una versión en borrador."""
    version = connection.execute(
        "SELECT estado FROM programa_version WHERE id = %(version_id)s FOR SHARE",
        {"version_id": version_id},
    ).fetchone()
    if version is None:
        raise not_found("version_not_found")
    ensure_draft(version["estado"])
    params = {"version_id": version_id, **phase.model_dump()}
    ensure_order_is_free(
        connection,
        "SELECT 1 FROM fase WHERE programa_version_id = %(version_id)s AND orden = %(order)s",
        params,
        "fase",
    )
    return Phase(**connection.execute(INSERT_PHASE, params).fetchone())


@router.post("/phases/{phase_id}/tasks", status_code=status.HTTP_201_CREATED)
def add_task(phase_id: int, task: TaskCreate, connection: Connection) -> Task:
    """Añade una tarea a una fase de una versión en borrador."""
    if not is_final_task_validated(task):
        raise api_error(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "final_task_not_validated",
            FINAL_TASK_NOT_VALIDATED_MESSAGE,
        )
    phase = find_draft_parent(
        connection, PHASE_VERSION_QUERY, phase_id, "phase_not_found"
    )
    params = {"phase_id": phase_id, **task.model_dump()}
    ensure_order_is_free(
        connection,
        "SELECT 1 FROM tarea WHERE fase_id = %(phase_id)s AND orden = %(order)s "
        "AND profesor_id IS NULL",
        params,
        "tarea",
    )
    task_id = connection.execute(INSERT_TASK, params).fetchone()["id"]
    tree = load_version_tree(connection, phase["version_id"])
    return next(t for p in tree.phases for t in p.tasks if t.id == task_id)


@router.post("/tasks/{task_id}/materials", status_code=status.HTTP_201_CREATED)
def add_material(
    task_id: int, material: MaterialCreate, connection: Connection
) -> Material:
    """Añade un material (enlace) a una tarea. Si ya hay profes en la versión, avisa a las que no la han hecho."""
    task = find_live_parent(connection, TASK_VERSION_QUERY, task_id, "task_not_found")
    added = insert_material(connection, task_id, material)
    if task["version_status"] != "borrador":
        for copy in fetch_pending_copies(connection, [task_id]):
            insert_material(connection, copy["id"], material)
        announce_new_material(connection, task)
    return added


def insert_material(
    connection: psycopg.Connection, task_id: int, material: MaterialCreate
) -> Material:
    params = {
        "task_id": task_id,
        "uploaded_by": DEMO_STAFF_USER_ID,
        **material.model_dump(),
    }
    return Material(**connection.execute(INSERT_MATERIAL, params).fetchone())


def announce_new_material(connection: psycopg.Connection, task: dict) -> None:
    create_news(
        connection,
        fetch_pending_cases(connection, task["phase_id"], task["id"]),
        "alta",
        f"Hay un material nuevo en «{task['name']}».",
        DEMO_STAFF_USER_ID,
        task_id=task["id"],
    )


@router.post("/versions/{version_id}/copy", status_code=status.HTTP_201_CREATED)
def copy_version(version_id: int, connection: Connection) -> VersionTree:
    """Borrador nuevo del mismo programa, copia de esta versión sin lo archivado."""
    source = find_copy_source(connection, version_id)
    draft_id = create_draft(connection, source["program_id"])
    copy_structure(connection, version_id, draft_id, keeps_origin=True)
    return load_version_tree(connection, draft_id)


@router.post("/versions/{version_id}/publish")
def publish_version(version_id: int, connection: Connection) -> VersionTree:
    """Publica un borrador: la versión publicada anterior del programa pasa a reemplazada."""
    version = connection.execute(
        "SELECT v.programa_id, v.estado, pr.activo "
        "FROM programa_version v JOIN programa pr ON pr.id = v.programa_id "
        "WHERE v.id = %(version_id)s FOR UPDATE OF v",
        {"version_id": version_id},
    ).fetchone()
    if version is None:
        raise not_found("version_not_found")
    if version["estado"] == "publicada":
        raise conflict("version_not_draft", ALREADY_PUBLISHED_MESSAGE)
    if version["estado"] == "reemplazada":
        raise conflict("version_not_draft", REPLACED_MESSAGE)
    ensure_program_is_active(version["activo"])
    issues = publish_issues(fetch_phases(connection, version_id))
    if issues:
        raise api_error_list(issues)
    # The whole request is one transaction (database.get_connection): both updates or none.
    connection.execute(REPLACE_PUBLISHED, {"program_id": version["programa_id"]})
    connection.execute(PUBLISH, {"version_id": version_id})
    return load_version_tree(connection, version_id)


def api_error_list(issues: list[Problem]) -> HTTPException:
    """409 with every problem at once (same body as app.errors), so the screen can show them all."""
    return HTTPException(
        status.HTTP_409_CONFLICT, detail=[issue.model_dump() for issue in issues]
    )
