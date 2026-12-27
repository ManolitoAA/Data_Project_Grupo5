---
tipo: adr
id: ADR-011
estado: propuesta   # propuesta | aceptada | rechazada | sustituida
fecha: 2026-12-24
decisores: [Javier]
sustituye: 
sustituida-por: 
tags: [adr, stack, backend, base-de-datos]
---
# ADR-011 · Acceso a datos de la API con SQL directo

> [!summary] Decisión en una frase
> La API (FastAPI) habla con PostgreSQL con **SQL escrito a mano mediante psycopg 3**, sin ORM ni herramienta de migraciones, porque el esquema ya vive en `db/schema.sql` y las consultas importantes son analíticas.

## Contexto
- El esquema está definido en SQL (`db/schema.sql`, ADR-003 y ADR-005) y es la fuente única: lo usan Docker, el seed y el diagrama E-R.
- Las consultas que dan valor al proyecto son analíticas: días en fase, fase actual, percentiles del semáforo con `percentile_cont` (ADR-008) y distribución por fase. Son SQL natural y en un ORM acabarían como SQL incrustado igualmente.
- Las demás operaciones son pocas y simples: marcar una tarea y validarla o rechazarla.
- Plazos: recorrido y API para el 31/12. El equipo ya conoce SQL por la BBDD; nadie ha trabajado con un ORM en este proyecto.
- `AGENTS.md` lo tenía como ⏳ PENDIENTE (ORM / migraciones).

## Opciones consideradas
| Opción | A favor | En contra |
|---|---|---|
| **SQL directo con psycopg 3** | Una dependencia. El SQL se lee igual que en `psql` y en la defensa. `schema.sql` sigue siendo la única fuente. Parámetros enlazados contra inyección SQL. | Hay que mapear filas a modelos Pydantic a mano. Sin migraciones automáticas. |
| SQLAlchemy Core | Consultas componibles en Python, independiente del driver | Una capa y una API más que aprender, y psycopg sigue siendo necesario debajo |
| SQLAlchemy ORM + Alembic | Modelos y migraciones versionadas | Duplica `schema.sql` en clases Python (dos fuentes que se desincronizan), trae otra herramienta y las consultas analíticas se escriben peor |
| SQLModel | Une Pydantic y ORM | Lo mismo que el ORM y además depende de SQLAlchemy |

## Alternativa sin dependencia
- La librería estándar de Python no trae driver de PostgreSQL, así que hace falta como mínimo uno. psycopg 3 es ese mínimo: es el driver de referencia y se usa directamente, sin nada encima.
- `psycopg[binary]` trae libpq compilada, así que no hace falta instalar nada del sistema en la imagen Docker.

## Decisión
**psycopg 3 con SQL a mano.**
- Una conexión por petición (`app/database.py`): hace commit si la petición va bien y rollback si falla. Si no hay BBDD, la API devuelve 503.
- Los parámetros siempre van enlazados (`%(nombre)s`), nunca concatenados en el texto SQL.
- El esquema solo cambia en `db/schema.sql`. En local se aplica recreando la BBDD (`docker compose down -v && docker compose up -d`).
- Sin pool de conexiones: con el tráfico del MVP no hace falta. Si hiciera falta, se añadiría `psycopg_pool`, del mismo proyecto.

## Consecuencias
- Positivas: dependencias mínimas (fastapi, uvicorn, psycopg; httpx2 solo para el TestClient). El SQL de la API se puede copiar y probar en `psql` tal cual.
- Negativas / deuda: sin migraciones versionadas. Cuando haya datos reales en Cloud SQL, cambiar el esquema exigirá scripts `ALTER` escritos a mano. El mapeo de filas a Pydantic es código propio.
- Qué tendría que pasar para revisarla: datos reales en producción que no se puedan recrear (necesitaremos migraciones versionadas), o que las consultas CRUD crezcan tanto que el SQL a mano se repita en más de tres sitios.

## Preguntas que nos pueden hacer en la defensa
> [!question]- ¿Por qué no un ORM, si es lo habitual?
> Porque el esquema ya está en SQL y es la fuente única, y nuestras consultas clave son analíticas (percentiles, agregados por fase). Un ORM duplicaría el esquema en Python y esas consultas acabarían en SQL igualmente.

> [!question]- ¿Y la inyección SQL?
> psycopg envía los valores como parámetros separados del texto de la consulta. Nunca se formatea SQL con cadenas.

> [!question]- ¿Cómo cambiáis el esquema sin migraciones?
> En local se recrea la BBDD desde `schema.sql` y el seed. En producción, mientras no haya datos reales que conservar, igual. Cuando los haya, es justo el disparador para revisar este ADR.

## Relacionado
- [ADR-001](<ADR-001 - Tipo de base de datos.md>) PostgreSQL · [ADR-005](<ADR-005 - Ajustes al modelo entidad-relación tras la revisión QA.md>) esquema · [ADR-008](<ADR-008 - Regla del semaforo.md>) semáforo (lo sustituirá el ADR de la #39)
- Issue #13 (API)
- [Índice de decisiones](Decisiones.md)
