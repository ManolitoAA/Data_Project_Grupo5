# Backend · API FastAPI

API que conecta el frontend con la BBDD. Acceso a datos con SQL directo (psycopg 3), sin ORM: ver [ADR-011](<../../docs/decisiones/ADR-011 - Acceso a datos de la API con SQL directo.md>).

## Arrancar

Con Docker, junto con la BBDD (desde la raíz del repo):

```bash
docker compose up -d --build
```

- Documentación interactiva (OpenAPI): http://localhost:8000/docs
- Comprobación de salud: http://localhost:8000/health (`{"status": "ok"}` si llega a la BBDD; 503 si no)

Para que el frontend pueda llamar a la API desde el navegador, tu `.env` necesita `CORS_ORIGINS` (ver `.env.example`).

## Endpoints

Contrato y reglas de negocio: [docs/arquitectura/Contrato API.md](<../../docs/arquitectura/Contrato API.md>). Configuración del recorrido (`/admin/countries`, `/admin/programs`, `/admin/versions`…): [docs/api/contrato-admin.md](../../docs/api/contrato-admin.md).

## Tests y estilo

```bash
pip install -r src/backend/requirements.txt pytest
pytest src/backend
ruff format src/backend && ruff check src/backend
```

- **Tests unitarios** (`test_journey.py`, `test_health.py`, `test_journey_config.py`, `test_journey_edit.py`): no necesitan la BBDD. Son los que ejecuta el CI.
- **Tests de integración** (`test_api_database.py`, `test_journey_config_database.py`, `test_journey_edit_database.py`, `test_journey_changes_database.py`, `test_program_versions_database.py`, `test_extra_tasks_database.py`): llaman a los endpoints contra la BBDD real con el seed, cada uno en una transacción que se deshace al final. Sin `TEST_DATABASE_URL` se saltan. Para ejecutarlos con la BBDD de Docker levantada (PowerShell; en Git Bash, antepón `MSYS_NO_PATHCONV=1`):

```bash
docker compose run --rm --no-deps --user root -v ./src/backend:/srv api sh -c 'pip install -q "pytest==9.2.0" && TEST_DATABASE_URL="$DATABASE_URL" python -m pytest -q -p no:cacheprovider'
```

## Estructura

```
app/
  main.py       ← aplicación, CORS, /health y registro de routers
  teachers.py   ← vista de profe: recorrido y marcar tareas
  news.py       ← novedades de la profe (#42): crearlas, leerlas y marcarlas como leídas
  admin.py      ← vista del equipo: pendientes de validar y validar/rechazar
  contacts.py   ← vista del equipo: contactos con cada profe
  journey_config.py ← configuración del recorrido (#42): países, programas, versiones, copiar, publicar y retirar
  journey_edit.py ← configuración del recorrido (#42): editar, ordenar y eliminar
  journey_changes.py ← configuración del recorrido (#42): archivar y recuperar con profes dentro
  extra_tasks.py ← tareas extraordinarias (#42): a una profe, a muchas y deshacer un envío
  affected_teachers.py ← a qué profes afecta un cambio en su versión
  config_schemas.py ← JSON de la configuración del recorrido
  journey.py    ← reglas del recorrido (fase actual, días, avance), sin BBDD
  schemas.py    ← forma del JSON de entrada y salida (Pydantic, camelCase)
  errors.py     ← formato de error {"detail": [{"code", "message"}]}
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
