import os
from collections.abc import Iterator
from typing import Annotated

import psycopg
from fastapi import Depends, Path, Query, status
from psycopg.rows import dict_row

from app.errors import api_error

CONNECT_TIMEOUT_SECONDS = 5
# Every id in the schema is a PostgreSQL integer: a bigger number is a 422, not a database error.
MAX_DATABASE_ID = 2_147_483_647


def get_connection() -> Iterator[psycopg.Connection]:
    """One connection per request: commits if the request succeeds, rolls back if it fails."""
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is not set (see .env.example)")
    try:
        connection = psycopg.connect(
            database_url, connect_timeout=CONNECT_TIMEOUT_SECONDS, row_factory=dict_row
        )
    except psycopg.OperationalError as error:
        raise api_error(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "database_unavailable",
            "Base de datos no disponible",
        ) from error
    with connection:
        yield connection


# scope="function": the commit runs before the response is sent, so a failed commit is an error
# instead of a 200 for data that was never saved (by default FastAPI ends it after responding).
Connection = Annotated[psycopg.Connection, Depends(get_connection, scope="function")]

IdInPath = Annotated[int, Path(ge=1, le=MAX_DATABASE_ID)]
ProgramIdFilter = Annotated[
    int | None, Query(alias="programId", ge=1, le=MAX_DATABASE_ID)
]
# profesor.codigo (ADR-010): PN- plus 6 characters without 0/O/1/I. Anything else is a 422.
TeacherCodeInPath = Annotated[str, Path(pattern=r"^PN-[A-HJ-NP-Z2-9]{6}$")]
