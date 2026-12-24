import os
from collections.abc import Iterator

import psycopg
from fastapi import HTTPException, status

CONNECT_TIMEOUT_SECONDS = 5


def get_connection() -> Iterator[psycopg.Connection]:
    """One connection per request: commits if the request succeeds, rolls back if it fails."""
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is not set (see .env.example)")
    try:
        connection = psycopg.connect(
            database_url, connect_timeout=CONNECT_TIMEOUT_SECONDS
        )
    except psycopg.OperationalError as error:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Base de datos no disponible"
        ) from error
    with connection:
        yield connection
