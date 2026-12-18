# AGENTS.md

Instrucciones para agentes de IA que trabajen en este repositorio (Data Project del Grupo 5). Las reglas completas están en [CONTRIBUTING.md](CONTRIBUTING.md); este resumen es de lectura obligatoria antes de proponer o hacer cambios.

## Estructura del repo

| Carpeta | Contenido |
|---|---|
| `src/frontend/` | Frontend |
| `src/backend/` | Backend (API) |
| `db/` | Esquema de PostgreSQL y datos simulados (seed) |
| `infra/` | Terraform para GCP (a partir del hito del 14/01) |
| `docs/` | Documentación, decisiones (ADR) y anotaciones del equipo |
| `.github/` | CI, plantilla de PR, CODEOWNERS y rulesets |

Las carpetas se crean cuando se necesitan; si una no existe todavía, créala siguiendo esta tabla en lugar de inventar otra ubicación.

## Stack

| Área | Decisión | Estado |
|---|---|---|
| Base de datos | PostgreSQL en Docker | Decidido |
| Nube | Google Cloud Platform (GCP) | Decidido |
| Infraestructura | Terraform | Decidido |
| Backend | Pendiente | Por decidir |
| Frontend | Pendiente | Por decidir |
| Gráficas | Pendiente | Por decidir |

No des por supuesta ninguna tecnología marcada como pendiente: pregunta o consulta el `README.md` de la carpeta correspondiente. Cuando se tome una decisión, se documenta con un ADR en `docs/` y se actualiza esta tabla.

## Convenciones de código

- Código, nombres de tablas y columnas en **inglés**. Documentación y mensajes de commit en **español**.
- Solo datos **simulados o anonimizados**: nunca datos personales reales.
- Secretos en `.env` (fuera del repo) y un `.env.example` sin valores reales.

## Comportamiento de los agentes

- **No hacer commits ni push sin autorización** expresa de la persona responsable.
- **No modificar directamente las ramas permanentes** (`develop` y `main`): todo cambio va en una rama de trabajo y entra por pull request.
- **No instalar ni añadir dependencias sin justificarlo** (para qué se necesita y por qué no basta lo que ya hay) y sin que lo apruebe una persona.
- **Ejecutar las pruebas correspondientes** antes de entregar cambios, e indicar en la PR qué se ha ejecutado y el resultado. Si no hay pruebas aplicables, decirlo explícitamente.
- No subir credenciales, tokens ni datos personales.
- No modificar `.github/CODEOWNERS`, `.github/rulesets/` ni la configuración de CI sin una issue que lo pida.
- No mezclar cambios no relacionados en una misma PR.
- Ante la duda sobre una regla, consultar `CONTRIBUTING.md` en lugar de suponer.

## Ramas y commits

- Ramas permanentes: `develop` (integración) y `main` (producción).
- Toda rama de trabajo sale de `develop` y se llama `tipo/<nº-issue>-descripcion-corta`, en minúsculas y con guiones.
- Prefijos válidos: `feature/`, `fix/`, `docs/`, `chore/`. No usar `hotfix/`.
- Una rama por tarea y un solo tipo de cambio por rama.
- Commits con Conventional Commits y descripción en español (`feat(db): añade esquema inicial`), cada uno con un cambio completo y aislado.

## Pull requests

- Destino: `develop`. Solo `develop` se promociona a `main`.
- Rellenar la plantilla de PR (`.github/pull_request_template.md`).
- La descripción debe incluir `Closes #N` (issue relacionada), escrito en el texto de la descripción.
- Revisa quien no ha hecho la tarea. Aprobaciones: 1 en PR hacia `develop`. En `develop` → `main` hacen falta 2, y **entre ellas debe estar obligatoriamente la del profesor**. Nadie aprueba su propia PR.
- Para mergear: CI en verde y sin conflictos.
- Merge a `develop`: **Squash and merge**. Merge a `main`: **Merge commit**. Nunca squash ni rebase en la promoción a `main`.

## Comandos

| Qué | Comando |
|---|---|
| Levantar los servicios | `docker compose up -d` (cuando exista `docker-compose.yml`) |
| Formato del backend | `ruff format src/backend && ruff check src/backend` (si el backend es Python) |
| Tests del backend | `pytest src/backend` (si el backend es Python) |

Actualiza esta tabla cuando cambie la forma de arrancar o probar el proyecto.
