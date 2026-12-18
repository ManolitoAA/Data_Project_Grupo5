---
tipo: adr
id: ADR-002
estado: propuesta   # propuesta | aceptada | rechazada | sustituida
fecha: 2026-12-17
decisores: [Manolo, Joaquín, Rafa, Javier]
sustituye: 
sustituida-por: 
tags: [adr, bbdd, cloud]
---
# ADR-002 · Base de datos en Docker en local y Cloud SQL con Terraform

> [!summary] Decisión en una frase
> En local levantamos **PostgreSQL 17 en Docker Compose** (`postgres:17-alpine`); en GCP usamos **Cloud SQL para PostgreSQL 17**, creado con **Terraform**. Así el motor y la versión son los mismos en los dos sitios, y la infraestructura queda en código, que es requisito del máster.

## Contexto
- [ADR-001](<ADR-001 - Tipo de base de datos.md>) fija el tipo de base de datos: PostgreSQL. Falta decidir **dónde corre** en cada entorno y **cómo se crea**.
- Hitos: BBDD en local con datos simulados el **21/12** (issue #2); despliegue en GCP con Terraform el **14/01**.
- Requisitos del máster: Terraform, CI/CD con GitHub Actions y coste de la app en euros.
- Somos cuatro personas con portátiles distintos: hace falta que `docker compose up -d` dé la misma BBDD a todos, sin instalar Postgres a mano.
- Lo que el equipo ya sabe: Docker y Compose con Postgres (Docker 3 y Docker 4 del máster).

## Opciones consideradas
| Opción | A favor | En contra |
|---|---|---|
| **A. Docker Compose en local + Cloud SQL con Terraform** | Mismo motor y versión en local y en GCP; entorno idéntico para todos; Cloud SQL gestiona backups, parches y alta disponibilidad; Terraform deja la infraestructura versionada y revisable en PR. | Cloud SQL cobra por instancia encendida aunque no haya uso; Terraform tiene curva de aprendizaje. |
| **B. Postgres instalado en cada portátil** | Sin Docker. | Versiones distintas en cada máquina; "en mi ordenador funciona"; choca con Postgres ya instalados (puerto 5432). |
| **C. Postgres en un contenedor dentro de Cloud Run o en una VM (Compute Engine)** | Más barato que Cloud SQL. | Cloud Run no tiene disco persistente para una BBDD; en una VM, backups, parches y seguridad pasan a ser trabajo nuestro. |
| **D. Crear Cloud SQL a mano desde la consola** | Rápido la primera vez. | No es reproducible ni revisable; incumple el requisito de Terraform. |

## Alternativa sin dependencia
- Docker y Terraform no son librerías del código: son herramientas de entorno. Docker ya lo usamos en el máster y Terraform es requisito.
- La carga del esquema y del seed no añade nada: la imagen oficial de Postgres ejecuta los `.sql` de `/docker-entrypoint-initdb.d` la primera vez que el volumen está vacío. SQL plano, sin herramienta de migraciones por ahora (esa decisión sigue ⏳ en el ADR de stack).
- Sin pgAdmin en el compose: cada persona usa su cliente (DBeaver, `psql`). Para una consulta rápida: `docker compose exec db psql -U <usuario> -d <bbdd>`.

## Decisión
**A.** Local:
- Un servicio `db` en `docker-compose.yml` con `postgres:17-alpine`, volumen con nombre (`pgdata`) y healthcheck con `pg_isready`, para que el backend espere con `depends_on: condition: service_healthy`.
- Puerto `5433:5432`, para no chocar con un Postgres nativo que ya escuche en el 5432.
- Credenciales en `.env` (fuera del repo); las variables se declaran sin valor en `.env.example`.
- Esquema y seed en `db/`, como scripts `.sql` que se ejecutan en orden: primero esquema, después seed.

GCP:
- Cloud SQL para PostgreSQL 17, en la región de Cloud Run, con el tier más pequeño que sirva para la demo.
- Creado con Terraform en `infra/`; el estado de Terraform no se versiona (ya está en `.gitignore`).
- Credenciales en Secret Manager, leídas por Cloud Run; nunca en el repo ni en variables de GitHub en texto plano.
- Se aplican los mismos `.sql` de `db/` contra Cloud SQL.

## Consecuencias
- Positivas:
  - Lo que funciona en local funciona en Cloud SQL: mismo motor y misma versión.
  - Cualquiera del equipo tiene la BBDD con datos simulados con un solo comando.
  - La infraestructura de GCP se revisa en PR como el resto del código y se puede destruir y recrear.
- Negativas / deuda que asumimos:
  - Cloud SQL tiene coste fijo mientras la instancia está encendida. Cifra exacta: **pendiente de la calculadora de GCP** para el apartado de costes. Mitigación: apagar la instancia fuera de demos.
  - Para recargar esquema o seed en local hay que borrar el volumen (`docker compose down -v`), lo que borra también los datos locales.
  - Sin herramienta de migraciones, los cambios de esquema en Cloud SQL se aplican a mano con scripts versionados hasta que el ADR de stack decida otra cosa.
- Qué tendría que pasar para revisarla:
  - Que el coste de Cloud SQL no sea asumible para Sonia: valorar un Postgres gestionado con capa gratuita.
  - Que el esquema cambie a menudo: añadir herramienta de migraciones (con su ADR).

## Preguntas que nos pueden hacer en la defensa
> [!question]- ¿Por qué Docker en local si al final va a Cloud SQL?
> Para que los cuatro tengamos la misma BBDD, con la misma versión que en producción, sin instalar nada a mano. Cloud SQL es el mismo motor, así que no hay sorpresas al desplegar.

> [!question]- ¿Por qué no meter Postgres en un contenedor en Cloud Run, que es más barato?
> Cloud Run no guarda datos en disco entre reinicios: perderíamos la BBDD. Una VM sí lo haría, pero entonces backups, parches y seguridad serían trabajo nuestro.

> [!question]- ¿Por qué Terraform y no crear la instancia desde la consola?
> Es requisito del máster y, además, deja la infraestructura en código: se revisa en PR, se reproduce y se puede borrar y volver a crear igual.

> [!question]- ¿Dónde están las contraseñas?
> En local, en `.env`, que no se sube al repo. En GCP, en Secret Manager.

## Relacionado
- [ADR-001 · Tipo de base de datos](<ADR-001 - Tipo de base de datos.md>)
- [Modelo de datos](<../arquitectura/Modelo de datos.html>)
- Issues: #2 (BBDD con Docker), #9 (seed de datos simulados)
- Máster: Docker 3, Docker 4
- [Índice de decisiones](Decisiones.md)
