"""News of a teacher's journey (issue #42): created with every change that affects her."""

from datetime import datetime
from typing import Annotated, Literal

import psycopg
from fastapi import APIRouter, Query, status

from app.database import Connection
from app.errors import api_error
from app.journey_data import find_case
from app.schemas import ApiModel

router = APIRouter(prefix="/teachers", tags=["profe"])

NewsType = Literal["alta", "archivo", "extraordinaria"]


class News(ApiModel):
    id: int
    type: NewsType
    message: str
    phase_name: str | None
    task_name: str | None
    created_at: datetime
    read_at: datetime | None


NEWS_QUERY = """
SELECT n.id, n.tipo AS type, n.mensaje AS message, f.nombre AS phase_name, t.nombre AS task_name,
       n.creado_en AS created_at, n.leida_en AS read_at
FROM novedad n
LEFT JOIN fase f  ON f.id = n.fase_id
LEFT JOIN tarea t ON t.id = n.tarea_id
WHERE n.profesor_id = %(case_id)s AND (%(include_read)s OR n.leida_en IS NULL)
ORDER BY n.creado_en DESC, n.id DESC
"""

INSERT_NEWS = """
INSERT INTO novedad (profesor_id, fase_id, tarea_id, tipo, mensaje, creada_por)
SELECT unnest(%(case_ids)s::int[]), %(phase_id)s, %(task_id)s, %(type)s, %(message)s, %(created_by)s
"""


def create_news(
    connection: psycopg.Connection,
    case_ids: list[int],
    news_type: NewsType,
    message: str,
    created_by: int,
    *,
    phase_id: int | None = None,
    task_id: int | None = None,
) -> None:
    params = {
        "case_ids": case_ids,
        "type": news_type,
        "message": message,
        "created_by": created_by,
        "phase_id": phase_id,
        "task_id": task_id,
    }
    connection.execute(INSERT_NEWS, params)


@router.get("/{code}/news")
def list_news(
    code: str,
    connection: Connection,
    include: Annotated[Literal["read"] | None, Query()] = None,
) -> list[News]:
    """Novedades sin leer, las más recientes primero (`?include=read`: también las leídas)."""
    params = {
        "case_id": find_case(connection, code).id,
        "include_read": include == "read",
    }
    return [News(**row) for row in connection.execute(NEWS_QUERY, params)]


@router.post("/{code}/news/{news_id}/read", status_code=status.HTTP_204_NO_CONTENT)
def mark_news_as_read(code: str, news_id: int, connection: Connection) -> None:
    """La profe pulsa «Entendido». Repetirlo no cambia la fecha."""
    updated = connection.execute(
        "UPDATE novedad SET leida_en = coalesce(leida_en, now()) "
        "WHERE id = %(news_id)s AND profesor_id = %(case_id)s RETURNING id",
        {"news_id": news_id, "case_id": find_case(connection, code).id},
    ).fetchone()
    if updated is None:
        raise api_error(
            status.HTTP_404_NOT_FOUND, "news_not_found", "No existe esa novedad"
        )
