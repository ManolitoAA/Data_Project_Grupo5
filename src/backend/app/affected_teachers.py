"""Who a change in a followed version affects (issue #42), and the extra copies of its tasks.

A teacher who had already gone past an unarchived task gets it as an extra task with the same origin
(see app/journey_changes.py): from then on that copy stands for the original in her journey.
"""

import psycopg

# Open cases with something of this phase (or this task) still to do. Doing her copy counts.
# An archived task only counts when it is the one asked about: who it would reach if it came back.
PENDING_CASES = """
SELECT DISTINCT p.id
FROM profesor p
JOIN fase f  ON f.programa_version_id = p.programa_version_id
JOIN tarea t ON t.fase_id = f.id AND t.profesor_id IS NULL
            AND (t.archivado_en IS NULL OR t.id = %(task_id)s)
WHERE p.estado IN ('activa', 'pausada')
  AND f.id = %(phase_id)s AND (%(task_id)s::int IS NULL OR t.id = %(task_id)s)
  AND (t.obligatoria OR %(task_id)s::int IS NOT NULL)
  AND NOT EXISTS (
        SELECT 1 FROM progreso g JOIN tarea x ON x.id = g.tarea_id
        WHERE g.profesor_id = p.id AND g.estado <> 'rechazada'
          AND (x.id = t.id OR (x.profesor_id = p.id AND x.origen_id = coalesce(t.origen_id, t.id))))
ORDER BY p.id
"""

# Copies of these tasks that their teachers have not done yet, archived or not.
PENDING_COPIES = """
SELECT x.id, x.profesor_id AS case_id, t.id AS task_id
FROM tarea t JOIN fase f ON f.id = t.fase_id
JOIN tarea x  ON x.origen_id = coalesce(t.origen_id, t.id) AND x.profesor_id IS NOT NULL
JOIN fase xf  ON xf.id = x.fase_id AND xf.programa_version_id = f.programa_version_id
LEFT JOIN progreso g ON g.tarea_id = x.id AND g.estado <> 'rechazada'
WHERE t.id = ANY(%(task_ids)s) AND g.id IS NULL
ORDER BY x.id
"""


def fetch_pending_cases(
    connection: psycopg.Connection, phase_id: int, task_id: int | None
) -> list[int]:
    params = {"phase_id": phase_id, "task_id": task_id}
    return [row["id"] for row in connection.execute(PENDING_CASES, params)]


def fetch_pending_copies(
    connection: psycopg.Connection, task_ids: list[int]
) -> list[dict]:
    return connection.execute(PENDING_COPIES, {"task_ids": task_ids}).fetchall()
