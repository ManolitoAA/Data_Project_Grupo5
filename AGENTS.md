# AGENTS.md — Data Project Grupo 5 · Profes Nómadas

> **Cómo se trabaja en este repo**, para personas y agentes de IA (Claude Code, Cursor, Copilot, Codex, Gemini…).
> **Qué es el proyecto** (negocio, glosario, hitos, equipo, enlaces): lee primero `PROJECT_INFO.md`.
> Cada dato vive en un solo fichero: si algo cambia, se cambia en su fichero y en el ADR correspondiente.
> Marcado como `⏳ PENDIENTE` = decisión aún abierta; no la inventes, pregunta o mira `docs/decisiones/`.

---

## 1. Stack

Cada decisión tiene su ADR en `docs/decisiones/` (índice: `docs/decisiones/Decisiones.md`). **No añadas librerías fuera de esta tabla sin ADR o acuerdo del equipo.**

| Capa | Tecnología | Estado |
|---|---|---|
| Backend / API | **Python + FastAPI** (OpenAPI autogenerado en `/docs`) | ✅ acordado |
| Base de datos | **PostgreSQL** (+ JSONB para lo semiestructurado). Local: Docker. GCP: Cloud SQL | ✅ aceptado — ADR-001 |
| Acceso a datos | **SQL directo con psycopg 3**, sin ORM ni migraciones; el esquema solo cambia en `db/schema.sql` | 🟡 propuesta — ADR-011 |
| Frontend | **React + Vite** en versión mínima (CSS propio, `fetch` nativo) | 🟡 propuesta — ADR-007 |
| Librería de gráficas | ⏳ PENDIENTE — **una sola** para todo el proyecto | |
| Auth / login | ⏳ PENDIENTE (hito 20/01) | |
| Despliegue | GCP · Cloud Run (previsto) · ⏳ resto pendiente de ADR | 🟡 |
| Infraestructura como código | Terraform | ✅ requisito |
| Documentos | ⏳ PENDIENTE (GCS previsto) | |
| CI/CD | GitHub Actions | ✅ requisito |
| Integraciones | GoHighLevel (CRM, no se modifica, solo su API), Vimeo, Google Drive | contexto |

---

## 2. Estructura del repositorio

Monorepo: una carpeta por pieza desplegable. **Cada carpeta se crea cuando su hito la necesita**, no antes (ver §4, sin sobreingeniería).

```
.
├── AGENTS.md            ← este fichero
├── PROJECT_INFO.md      ← qué es el proyecto: negocio, glosario, hitos, equipo
├── CONTRIBUTING.md      ← ramas, PRs, aprobaciones y CI
├── CLAUDE.md            ← importa PROJECT_INFO.md y AGENTS.md
├── docker-compose.yml   ← entorno local: BBDD + API (el frontend se arranca aparte)
├── .env.example         ← variables necesarias, sin valores reales
├── db/                  ← esquema, migraciones y seed de datos simulados      (21/12) ⏳ lo define bbdd-docker
├── src/backend/         ← API FastAPI (un servicio Cloud Run)                 (31/12)
├── src/frontend/        ← web responsive, mobile-first                         (31/12)
├── .github/             ← CI, plantilla de PR, CODEOWNERS y rulesets (ver CONTRIBUTING.md)
├── infra/               ← Terraform de GCP                                     (14/01)
├── data/                ← histórico anonimizado de Sonia (CSV) y carga         (cuando llegue el CSV)
└── docs/                ← documentación en markdown: ADRs, arquitectura, negocio, Q&A
```

`docs/` sigue sus propias convenciones: ver `docs/00 Data Project.md`. ADRs en `docs/decisiones/ADR-NNN - Título.md` con la plantilla `docs/_plantillas/ADR.md`.

---

## 3. Comandos

> Mantén esta sección al día: es lo primero que lee un agente. El arranque paso a paso está en `README.md` (§Cómo arrancarlo).
> **Antes de nada, crea el `.env`** copiando `.env.example`: sin él, `docker compose` falla y el frontend usa mocks sin avisar.
> **El frontend no va en Docker:** se arranca aparte, en otra terminal.

| Qué | Comando |
|---|---|
| Levantar BBDD y API en local | `docker compose up -d --build --wait` → http://localhost:8000/docs |
| Regenerar los datos simulados con fecha de hoy | `python db/generate_seed.py` y después recrear la BBDD |
| Consola SQL de la BBDD | `docker compose exec db psql -U profes -d profes_nomadas` |
| Recrear la BBDD desde cero (borra los datos locales) | `docker compose down -v` y después `docker compose up -d --build --wait` |
| Instalar dependencias del backend | `pip install -r src/backend/requirements.txt pytest` |
| Regenerar el lockfile del backend | `uv pip compile src/backend/requirements.in -o src/backend/requirements.txt --python-version 3.12 --python-platform linux` |
| Tests backend | `pytest src/backend` (los de integración con la BBDD: ver `src/backend/README.md`) |
| Lint / formato backend | `ruff format src/backend && ruff check src/backend` |
| Arrancar frontend (aparte de Docker) | `cd src/frontend && npm ci && npm run dev` → http://localhost:5173 |
| Tests del frontend | `cd src/frontend && npm test` |
| Plan de infraestructura | `cd infra && terraform plan` |
| Actualizar grafo de conocimiento | `graphify update .` |

---

## 4. Convenciones

### Idioma
- **Código en inglés**: variables, funciones, clases, endpoints, ramas.
- **Base de datos en español**: tablas, columnas y valores de estado se llaman exactamente como en el diagrama ER `docs/Modelo_Datos/modelo_er.svg` y el ADR-005 (`profesor`, `fase_id`, `fecha_real`, `'trabajando'`…). Así el esquema, el seed y el diagrama E-R hablan el mismo idioma. En el SQL se usan tal cual; no se traducen ni se crean alias en inglés.
- **Títulos en inglés**: commits, PRs e issues (`feat(api): add phase progress endpoint`). **Descripción en español**: cuerpo del commit, de la PR y de la issue.
- **Documentación, ADRs, comentarios de negocio y conversación con el equipo en español.**
- Fuera de la base de datos, los términos del glosario se traducen siempre igual en el código (`teacher`, `program`, `profile`, `phase`, `task`, `material`, `lead`).

### Git (resumen; la norma completa está en `CONTRIBUTING.md`)
- Ramas permanentes: `develop` (integración) y `main` (producción, una promoción por entrega). **Nunca** push directo a ninguna.
- Toda rama sale de `develop` y se llama `tipo/<nº-issue>-descripcion-corta`: `feature/`, `fix/`, `docs/`, `chore/`.
- PR a `develop`: 1 aprobación de otra persona, CI en verde, `Closes #N` en la descripción, **squash**.
- PR `develop` → `main`: 2 aprobaciones (una de Javi, capitán del equipo), **merge commit**.
- Cada aprobación lleva **evidencias de prueba** del autor y del revisor (`CONTRIBUTING.md`, §Evidencias de prueba).
- **Conventional Commits** en commits y títulos de PR. PRs pequeñas y de un solo propósito; si cambia una decisión de arquitectura, la PR incluye su ADR.
- No modifiques `.github/CODEOWNERS`, `.github/rulesets/` ni el CI sin una issue que lo pida.

### Dependencias (regla dura)
- **Por defecto, ninguna.** Antes de añadir una dependencia, comprueba en este orden: ¿ya está en el código? ¿lo da la stdlib o la plataforma (Python, navegador, PostgreSQL)? ¿son menos de ~50 líneas propias? Si alguna respuesta es sí, no se añade.
- Una dependencia nueva solo entra con **justificación escrita en la PR**: qué resuelve, por qué no basta lo anterior, qué alternativas se miraron. Si es estructural (framework, ORM, librería de gráficas, auth), además **ADR**.
- Nada de librerías para una sola función (formatear fechas, `left-pad`, validar un email, un "helper" de HTTP encima de otro).
- Una sola librería por necesidad: si ya hay una de gráficas, de fechas o de HTTP, no se añade otra.
- Versiones fijadas (lockfile versionado).

### Sin sobreingeniería
- Se construye lo que pide el hito actual, no lo que "quizá haga falta". Nada de capas, interfaces, factorías, plugins, opciones de configuración ni carpetas "para el futuro".
- Una abstracción solo aparece cuando hay **tres** usos reales que la necesitan, no antes.
- Ningún framework o patrón "por tenerlo" (microservicios, colas, cachés, CQRS, Kubernetes…) sin un problema medido que lo justifique y su ADR.
- Si existe una solución más simple que funciona, gana la simple. Borrar código es mejor que añadirlo.
- Las carpetas también: solo se crean cuando van a tener contenido.

### Clean code
- **Nombres** que dicen qué es o qué hace (`days_in_phase`, `get_stalled_teachers`), sin abreviaturas inventadas (`cfg`, `tmp2`, `mgr`). Booleanos como pregunta (`is_completed`, `has_paid`).
- **Funciones pequeñas con una sola responsabilidad**: si necesitas "y" para describirla, son dos. Orientativo: < 30 líneas, ≤ 3 parámetros.
- **Sin efectos ocultos**: una función que consulta no modifica; una que modifica lo dice en el nombre.
- **Sin duplicación de lógica de negocio**: cada regla (p. ej. cuándo una profe está "parada") vive en un único sitio.
- **Errores explícitos**: nada de `except: pass` ni errores silenciados; validar en la frontera (entrada de la API), confiar dentro.
- **Comentarios solo para el porqué**, nunca para repetir lo que el código ya dice. Código muerto o comentado se borra (está en git).
- **Sin números ni textos mágicos**: constantes con nombre; y lo que Sonia pueda cambiar, en la BBDD.
- Un solo estilo por lenguaje, aplicado por linter/formatter en el CI (⏳ se fija con el stack).
- Sin configuración hardcodeada: todo lo que cambie entre entornos va en variables de entorno, declaradas en `.env.example`.
- Lo dinámico (fases, tareas, materiales) vive en la **BBDD**, nunca en constantes del código.
- Lógica nueva no trivial lleva su test.

---

## 5. Reglas para agentes de IA

1. **No leas, edites ni imprimas `.env`** ni ningún fichero de secretos (`*.pem`, `*.key`, credenciales de GCP). Si necesitas saber qué variables existen, lee `.env.example`. Si falta una, añádela a `.env.example` sin valor y avisa.
2. **Nunca escribas secretos** (contraseñas, tokens, claves) en código, tests, logs, commits ni documentación.
3. **Datos:** el proyecto trabaja con datos **anonimizados** (un código en vez del nombre) y datos **simulados**. No introduzcas datos personales reales en seeds, tests ni ejemplos.
4. **No hagas commit, push ni merge** sin que una persona lo pida explícitamente. Nunca a `develop` ni a `main`.
5. **No inventes decisiones pendientes** (`⏳` en este fichero): pregunta o propón un ADR.
6. **Una decisión de arquitectura = un ADR** en `docs/decisiones/`, con el porqué. Es lo que nos preguntarán en la defensa.
7. Antes de tocar algo, lee el README de la carpeta y el ADR relacionado. Respeta la estructura del §2.
8. Usa el glosario de `PROJECT_INFO.md`. No crees sinónimos.
9. Responde al equipo en **español**.
10. **Ejecuta las pruebas** que apliquen antes de entregar y deja las evidencias en la PR: como autor, en `## Criterios de aceptación` y `## Evidencias del autor`; como revisor, en una review con `## Evidencias de revisión`. Formato en `CONTRIBUTING.md` (§Evidencias de prueba).

### Documentación (`docs/`)
- Índice: `docs/00 Data Project.md`.
- ADRs en `docs/decisiones/ADR-NNN - Título.md` con la plantilla `docs/_plantillas/ADR.md`; añadir la fila en `docs/decisiones/Decisiones.md`.
- Toda decisión de arquitectura o stack necesita un ADR.

### graphify

Este proyecto tiene un grafo de conocimiento en `graphify-out/` (solo local, está en `.gitignore`).

When the user types `/graphify`, invoke the `skill` tool with `skill: "graphify"` before doing anything else.

Rules:
- For codebase questions, first run `graphify query "<question>"` when graphify-out/graph.json exists. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- Dirty graphify-out/ files are expected after hooks or incremental updates; dirty graph files are not a reason to skip graphify. Only skip graphify if the task is about stale or incorrect graph output, or the user explicitly says not to use it.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).
