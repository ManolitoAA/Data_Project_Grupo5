import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import (
    admin,
    contacts,
    extra_tasks,
    journey_changes,
    journey_config,
    journey_edit,
    news,
    teachers,
)
from app.database import Connection

app = FastAPI(
    title="Profes Nómadas API",
    description="Seguimiento del recorrido de cada profe y panel del equipo.",
    version="0.2.0",
)


def allowed_origins() -> list[str]:
    raw_origins = os.environ.get("CORS_ORIGINS", "")
    return [origin.strip() for origin in raw_origins.split(",") if origin.strip()]


app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins(),
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
)
app.include_router(teachers.router)
app.include_router(admin.router)
app.include_router(contacts.router)
app.include_router(journey_config.router)
app.include_router(journey_edit.router)
app.include_router(journey_changes.router)
app.include_router(news.router)
app.include_router(extra_tasks.router)


@app.get("/health", tags=["sistema"])
def health(connection: Connection) -> dict[str, str]:
    """Comprueba que la API responde y llega a la base de datos."""
    connection.execute("SELECT 1")
    return {"status": "ok"}
