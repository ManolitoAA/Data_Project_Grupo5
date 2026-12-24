import os
from typing import Annotated

import psycopg
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import get_connection

app = FastAPI(
    title="Profes Nómadas API",
    description="Seguimiento del recorrido de cada profe y panel del equipo.",
    version="0.1.0",
)


def allowed_origins() -> list[str]:
    raw_origins = os.environ.get("CORS_ORIGINS", "")
    return [origin.strip() for origin in raw_origins.split(",") if origin.strip()]


app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins(),
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["Content-Type"],
)

Connection = Annotated[psycopg.Connection, Depends(get_connection)]


@app.get("/health", tags=["sistema"])
def health(connection: Connection) -> dict[str, str]:
    """Comprueba que la API responde y llega a la base de datos."""
    connection.execute("SELECT 1")
    return {"status": "ok"}
