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
| Frontend | React + Vite |
| API | Python + FastAPI |
| Base de datos | PostgreSQL (Docker en local, Cloud SQL en GCP) |
| Despliegue | Google Cloud (Cloud Run) con Terraform |
| CI/CD | GitHub Actions |

El detalle de cada capa, y lo que aún está por decidir, está en [AGENTS.md](AGENTS.md#1-stack). El porqué de cada decisión, en los [ADRs](docs/decisiones/Decisiones.md).

## Estado

La aplicación funciona de punta a punta **en local**, con datos simulados:

- **Pantalla de la profe**: su recorrido, «¿Cómo voy?», marcar tareas y las novedades de su recorrido.
- **Panel del equipo**: cola de tareas por validar, semáforo, ficha de cada profe con sus contactos y resumen por fase.
- **Configuración**: países, programas, fases, tareas y materiales, con versiones, sin tocar código.
- **API** (FastAPI) y **base de datos** (PostgreSQL, 11 tablas): [contrato de la API](<docs/arquitectura/Contrato API.md>) y [diagrama ER](docs/Modelo_Datos/modelo_er.svg).
- **CI** con checks de formato, seguridad, tests, integración y evidencias de prueba en cada PR.

Faltan el despliegue en GCP y el login. Las fechas de cada entrega están en [PROJECT_INFO.md](PROJECT_INFO.md#2-hitos).

## Cómo arrancarlo

**Requisitos**

| Programa | Versión | Para qué |
|---|---|---|
| Docker Desktop | Cualquiera reciente, **abierto** | Base de datos y API |
| Node.js | 20.19 o superior de la rama 20, o 22.12 en adelante | Frontend |
| Python | 3.10 o superior, sin instalar nada más | Generar los datos simulados |

Todos los comandos se lanzan desde la raíz del repositorio. Valen para PowerShell y para Git Bash, salvo donde se indica.

**1. Crea el fichero `.env`** (solo la primera vez)

```powershell
Copy-Item .env.example .env     # PowerShell
```

```bash
cp .env.example .env            # Git Bash, macOS o Linux
```

Vale tal cual, sin cambiar nada. Si ya tenías un `.env`, no se actualiza solo: comprueba que tiene todas las variables de `.env.example`, sobre todo `VITE_API_URL=http://localhost:8000`.

**2. Genera los datos simulados con la fecha de hoy**

```bash
python db/generate_seed.py      # en macOS o Linux: python3
```

El semáforo cuenta los días hasta hoy, así que con datos de hace una semana salen muchas más profes paradas de la cuenta. El script cambia `db/seed.sql`: no hace falta subirlo (`git restore db/seed.sql` lo deja como estaba).

**3. Levanta la base de datos y la API**

```bash
docker compose down -v
docker compose up -d --build --wait
```

⚠️ `down -v` **borra los datos locales**. Hace falta para cargar los del paso 2, porque la base de datos solo los lee cuando está vacía. Si solo quieres volver a arrancar sin perder nada, usa la segunda línea.

Al terminar, <http://localhost:8000/health> responde `{"status":"ok"}`.

**4. Arranca el frontend.** No va en Docker: se queda abierto en su propia terminal.

```bash
cd src/frontend
npm ci
npm run dev
```

**5. Abre las tres pantallas**

| Pantalla | URL |
|---|---|
| La profe | <http://localhost:5173/> |
| El equipo | <http://localhost:5173/?vista=admin> |
| Configuración del recorrido | <http://localhost:5173/?vista=configuracion> |

Para ver a otra profe: `http://localhost:5173/?codigo=PN-…`. Los endpoints se pueden probar en <http://localhost:8000/docs>.

**Si algo falla**

| Qué pasa | Qué hacer |
|---|---|
| Docker dice que no puede conectar | Abre Docker Desktop y espera a que termine de arrancar |
| Marcas una tarea, recargas y ya no está marcada | El frontend está usando datos de prueba en memoria: `VITE_API_URL` está vacío en tu `.env`. Ponle `http://localhost:8000` y reinicia `npm run dev` |
| Has cambiado el `.env` y no se nota | Reinicia `npm run dev`. Para las variables de la base de datos o de la API, repite el paso 3 |
| Las pantallas dan error al cargar | Comprueba que <http://localhost:8000/health> responde y que el frontend está en el puerto **5173**. Si estaba ocupado, Vite usa el 5174, y la API no acepta peticiones desde ahí: cierra el otro proceso |
| Un puerto está ocupado | La aplicación usa el 5433 (base de datos), el 8000 (API) y el 5173 (frontend) |

Para parar la base de datos y la API sin perder los datos: `docker compose stop`. El frontend se para con `Ctrl + C`.

## Documentación

| Quiero saber… | Dónde |
|---|---|
| Qué es el proyecto, el glosario, el equipo y los hitos | [PROJECT_INFO.md](PROJECT_INFO.md) |
| Cómo se trabaja: stack, convenciones y reglas | [AGENTS.md](AGENTS.md) |
| Cómo contribuir: ramas, PRs y evidencias | [CONTRIBUTING.md](CONTRIBUTING.md) |
| Por qué se decidió cada cosa | [Decisiones (ADRs)](docs/decisiones/Decisiones.md) |
| Cómo hacer la demo en 5 minutos | [Guion de la demo](docs/guion-demo.md) |
| Todo lo demás | [Índice de documentación](<docs/00 Data Project.md>) |