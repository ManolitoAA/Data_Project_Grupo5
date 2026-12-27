# db/ · Base de datos local

PostgreSQL 17 en Docker con el esquema del modelo de datos y datos simulados.

| Fichero | Qué es |
|---|---|
| `schema.sql` | Las 11 tablas con sus PK, FK, `UNIQUE` y `CHECK`. Modelo: `docs/Modelo_Datos/modelo_er.svg`, ADR-005, ADR-009 (contactos) y ADR-010 (versiones del recorrido). |
| `seed.sql` | Datos simulados (ADR-004). Se genera con `generate_seed.py`, no se edita a mano. |
| `generate_seed.py` | Script que genera `seed.sql`. |

## Levantarla

Requisitos: Docker Desktop arrancado.

```bash
cp .env.example .env          # solo la primera vez (PowerShell: Copy-Item .env.example .env)
docker compose up -d --wait
```

Al crear el volumen por primera vez, Postgres ejecuta en orden `schema.sql` y `seed.sql`.
`--wait` espera al healthcheck: si el esquema o el seed fallan, el contenedor no queda sano.

Comprobar que ha cargado:

```bash
docker compose logs db | grep -E "ERROR|running /docker-entrypoint"
```

Deben aparecer `01_schema.sql` y `02_seed.sql` y ningún `ERROR`.

## Conectarse

| Dato | Valor |
|---|---|
| Host | `localhost` |
| Puerto | `5433` (no el 5432, para no chocar con un Postgres instalado en el equipo) |
| Base, usuario y contraseña | los de tu `.env` |

Consola SQL sin instalar nada:

```bash
docker compose exec db psql -U profes -d profes_nomadas
```

Dentro de psql: `\dt` lista las tablas, `\d profesor` muestra una tabla con sus reglas y `\q` sale.

## Cambiar el esquema o el seed

Los scripts de inicio **solo se ejecutan con el volumen vacío**. Después de tocar `schema.sql` o `seed.sql` hay que recrear la base:

```bash
docker compose down -v        # borra el volumen: se pierden los datos locales
docker compose up -d --wait
```

Las secuencias de los `id` las reajusta el propio `seed.sql` al final, así que los `INSERT` nuevos continúan desde el último id.
