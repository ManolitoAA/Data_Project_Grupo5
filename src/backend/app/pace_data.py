"""Reading from the database how long each task usually takes, for the traffic light (ADR-012).

The rule that turns these days into thresholds lives in app/pace.py; this module only reads.
"""

from collections.abc import Iterator
from datetime import date
from itertools import groupby
from operator import itemgetter

import psycopg

from app.journey import TeacherCase
from app.pace import PaceThresholds, finished_task_days, pace_thresholds, with_pace
from app.schemas import Journey, JourneyPhase, JourneyTask

# Every case of these programs, finished or not. Copies of a task in later versions share the
# history of the original one (ADR-010).
PROGRAM_HISTORY = """
SELECT p.id AS case_id, p.fecha_inicio AS case_start, f.id AS phase_id,
       f.archivado_en IS NOT NULL AS phase_is_archived, f.archivado_en::date AS phase_archived_at,
       t.id, COALESCE(t.origen_id, t.id) AS origin_id,
       t.obligatoria AS is_required, t.es_final AS is_final,
       FALSE AS is_extra, t.archivado_en IS NOT NULL AS is_archived,
       t.archivado_en::date AS archived_at,
       g.estado AS progress_status, g.fecha_real AS completed_at,
       COALESCE(g.fiabilidad <> 'baja', FALSE) AS has_reliable_date
FROM profesor p
JOIN fase f  ON f.programa_version_id = p.programa_version_id
JOIN tarea t ON t.fase_id = f.id AND t.profesor_id IS NULL
LEFT JOIN progreso g ON g.tarea_id = t.id AND g.profesor_id = p.id
WHERE p.programa_id IN (SELECT programa_id FROM programa_version WHERE id = ANY(%(version_ids)s))
ORDER BY p.id, f.orden, t.orden, t.id
"""


def group_rows(rows: list[dict], key: str) -> Iterator[list[dict]]:
    """Consecutive rows with the same key (the query already returns them in order)."""
    return (list(group) for _, group in groupby(rows, key=itemgetter(key)))


def history_phases(case_rows: list[dict]) -> list[JourneyPhase]:
    """Only the fields the phase rules read; these rows come from the database and never leave the API."""
    return [
        JourneyPhase.model_construct(
            id=rows[0]["phase_id"],
            is_archived=rows[0]["phase_is_archived"],
            archived_at=rows[0]["phase_archived_at"],
            tasks=[JourneyTask.model_construct(**row) for row in rows],
        )
        for rows in group_rows(case_rows, "phase_id")
    ]


def reliable_days_by_origin(history: list[dict]) -> dict[int, list[int]]:
    """Days each finished case took, by original task."""
    days_by_origin: dict[int, list[int]] = {}
    for case_rows in group_rows(history, "case_id"):
        origin_ids = {
            row["id"]: row["origin_id"] for row in case_rows if row["has_reliable_date"]
        }
        phases = history_phases(case_rows)
        for task, days in finished_task_days(phases, case_rows[0]["case_start"]):
            if task.id in origin_ids:
                days_by_origin.setdefault(origin_ids[task.id], []).append(days)
    return days_by_origin


def fetch_pace_thresholds(
    connection: psycopg.Connection, version_ids: set[int]
) -> dict[int, PaceThresholds | None]:
    """How long each task of these versions' programs usually takes, by task id."""
    params = {"version_ids": list(version_ids)}
    history = connection.execute(PROGRAM_HISTORY, params).fetchall()
    thresholds = {
        origin_id: pace_thresholds(days)
        for origin_id, days in reliable_days_by_origin(history).items()
    }
    return {row["id"]: thresholds.get(row["origin_id"]) for row in history}


def add_paces(
    connection: psycopg.Connection,
    cases: list[TeacherCase],
    journeys: list[Journey],
    today: date,
) -> list[Journey]:
    """Reads the history once for all the journeys, not once per teacher."""
    thresholds = fetch_pace_thresholds(connection, {case.version_id for case in cases})
    return [with_pace(journey, thresholds, today) for journey in journeys]
