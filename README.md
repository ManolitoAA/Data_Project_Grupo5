# Data_Project_Grupo5
Repo del Data Project del Grupo 5

# Profes Nómadas · Data Project Grupo 5

Aplicación para seguir el proceso de cada profe que quiere trabajar en Irlanda **como si fuera un paquete de DHL**: en qué fase está, qué le queda y si se ha quedado parada.

Proyecto del máster de EDEM para el cliente [Profes Nómadas](https://www.profesnomadas.com).

---

## El problema

Profes Nómadas ayuda a profesores españoles a trabajar en Irlanda en tres programas: **Crèche** (0-5 años), **Primaria** y **Secundaria**.

Hoy el seguimiento es manual y está repartido entre varias herramientas (WhatsApp, CRM, Drive, aula virtual, Notion, web). Para saber cómo va una profe hay que mirar en varios sitios, y nada avisa cuando alguien se atasca en un trámite.

## Qué construimos

| Pieza | Para quién | Qué hace |
|---|---|---|
| **Pantalla de la profe** | La profe | Ve sus fases y sus tareas, marca lo que ha hecho y sabe qué viene después. Objetivo: *calmar la ansiedad*. |
| **Panel del equipo** | Equipo de Profes Nómadas | Vista agregada de todas las profes, con un **semáforo** de quién va bien y quién se ha quedado parada. |
| **Los datos** | Equipo y análisis | Histórico ordenado: cuánto dura cada fase, dónde se atascan y qué se asocia a llegar a Irlanda. |

Las fases, las tareas y los materiales **no están en el código**: se crean desde el panel del equipo y se guardan en la base de datos. Así, Profes Nómadas puede cambiar el recorrido sin depender de nosotros.

Los datos personales se protegen: fuera de la tabla de usuarios, cada profe se identifica por un **código anónimo**, y en desarrollo solo se usan **datos simulados**.

## Stack

| Capa | Tecnología |
|---|---|
| API | Python + FastAPI |
| Base de datos | PostgreSQL (Docker en local, Cloud SQL en GCP) |
| Despliegue | Google Cloud (Cloud Run) con Terraform |
| CI/CD | GitHub Actions |

El detalle de cada capa, y lo que aún está por decidir, está en [AGENTS.md](AGENTS.md#1-stack). El porqué de cada decisión, en los [ADRs](docs/decisiones/Decisiones.md).

## Estado

El proyecto está en marcha. Ya están:

- **Modelo de datos** (11 tablas): [diagrama ER](docs/Modelo_Datos/modelo_er.svg) y [ADR-003](<docs/decisiones/ADR-003 - Modelo entidad-relación del MVP.md>).
- **Datos simulados**: 200 profes ficticias, reproducibles, en [`db/`](db/).
- **CI** con checks de formato, seguridad, tests, integración y evidencias de prueba en cada PR.

Falta la API, el frontend y el despliegue en GCP. Las fechas de cada entrega están en [PROJECT_INFO.md](PROJECT_INFO.md#2-hitos).

## Cómo arrancarlo

> ⏳ El entorno local con Docker Compose (base de datos + API + frontend) aún no está en el repositorio. Esta sección se completará cuando lo esté.

Por ahora se pueden regenerar los datos simulados. Solo hace falta Python 3.10 o superior, sin dependencias:

```bash
python3 db/generate_seed.py
```

El script escribe `db/seed.sql`. Usa siempre la misma semilla, así que da los mismos datos cada vez, con las fechas calculadas a partir del día en que se ejecuta.

## Documentación

| Quiero saber… | Dónde |
|---|---|
| Qué es el proyecto, el glosario, el equipo y los hitos | [PROJECT_INFO.md](PROJECT_INFO.md) |
| Cómo se trabaja: stack, convenciones y reglas | [AGENTS.md](AGENTS.md) |
| Cómo contribuir: ramas, PRs y evidencias | [CONTRIBUTING.md](CONTRIBUTING.md) |
| Por qué se decidió cada cosa | [Decisiones (ADRs)](docs/decisiones/Decisiones.md) |
| Todo lo demás | [Índice de documentación](<docs/00 Data Project.md>) |