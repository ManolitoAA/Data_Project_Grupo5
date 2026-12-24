# Backend · API FastAPI

API que conecta el frontend con la BBDD. Acceso a datos con SQL directo (psycopg 3), sin ORM: ver [ADR-009](<../../docs/decisiones/ADR-009 - Acceso a datos de la API con SQL directo.md>).

## Arrancar

Con Docker, junto con la BBDD (desde la raíz del repo):

```bash
docker compose up -d --build
```

- Documentación interactiva (OpenAPI): http://localhost:8000/docs
- Comprobación de salud: http://localhost:8000/health (`{"status": "ok"}` si llega a la BBDD; 503 si no)

Para que el frontend pueda llamar a la API desde el navegador, tu `.env` necesita `CORS_ORIGINS` (ver `.env.example`).

## Tests y estilo

```bash
pip install -r src/backend/requirements.txt pytest
pytest src/backend
ruff format src/backend && ruff check src/backend
```

Los tests no necesitan la BBDD: sustituyen la conexión con `app.dependency_overrides`.

## Estructura

```
app/
  main.py       ← aplicación, CORS y endpoints
  database.py   ← una conexión por petición (DATABASE_URL)
tests/          ← pytest
requirements.in   ← dependencias directas
requirements.txt  ← lockfile generado (no editar a mano)
```

## Dependencias

Se añaden en `requirements.in` y se regenera el lockfile:

```bash
uv pip compile src/backend/requirements.in -o src/backend/requirements.txt --python-version 3.12 --python-platform linux
```

Antes de añadir una, lee la regla de dependencias de `AGENTS.md` (§4).
