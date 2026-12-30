# Frontend · Profes Nómadas (mock del MVP)

React + Vite (ADR-007). Mock navegable de la pantalla de la profe (#5) y del panel del equipo (#6).

## Arrancar

Los pasos para arrancar la aplicación entera están en el [README principal](../../README.md#cómo-arrancarlo).

Otros comandos, desde `src/frontend`:

```bash
npm run build      # genera dist/
npm test           # reglas de la vista del equipo (node --test, sin dependencias)
```

## Pantallas

| URL | Qué enseña con mocks (con la API existen los mismos códigos, pero su recorrido puede ser otro) |
|---|---|
| `/?codigo=PN-6LJFWD` (por defecto) | Primaria, al ritmo normal, en «Espera y número». |
| `/?codigo=PN-BY6VCH` | Crèche, parada 52 días en «Búsqueda». |
| `/?codigo=PN-9MSH64` | Secundaria, con «Guías docentes traducidas» rechazada. |
| `/?codigo=PN-NP6WLB` | Crèche, ya trabajando en Irlanda. |
| `/?codigo=PN-5HGD74` | Primaria, en pausa. |
| `/?codigo=PN-000000` | Código inexistente. |
| `/?vista=admin&profe=PN-…` | La vista del equipo con la ficha de esa profe abierta. |
| `/?vista=admin` | Vista del equipo (#41): «Profes» (pendientes de validar, lista y ficha) y «Resumen» (semáforo por fase, sin datos personales). |
| `/?vista=configuracion` | Configuración del recorrido (#42). |

## Datos

Todo el acceso a datos pasa por `src/api.js`. Con una URL en `VITE_API_URL` llama a la API con `fetch`; con la variable vacía usa los mocks en memoria de `src/mocks/`, y los cambios se pierden al recargar. Las pantallas no cambian. Las variables se leen del `.env` de la raíz del repositorio (`envDir` en `vite.config.js`), no de esta carpeta: ver el [README principal](../../README.md#cómo-arrancarlo).

Los datos de la vista del equipo (`src/mocks/team.json`) son una muestra de 36 profes: respuestas reales de la API sobre `db/seed.sql` a 27/12/2026. Las tareas pendientes y la rechazada están añadidas a mano, porque el seed no tiene ninguna. `src/mocks/team.js` las sirve con la forma de la API, pero no recalcula la fase actual ni el semáforo.

### País y programa

El panel identifica cada programa por su `programId`, porque «Primaria» puede existir en varios países. El selector de país solo aparece cuando hay más de uno; con los mocks solo está Irlanda. Al elegir un país salen sus programas. El nombre del país lo pone el navegador a partir del código (`IE`).

### Endpoints que usa la vista del equipo

El contrato está en `docs/arquitectura/Contrato API.md`.

| Endpoint | Para qué |
|---|---|
| `GET /admin/overview` | Lista, cola, resumen, países, semáforo y tarea lenta (ADR-012) |
| `GET /admin/teachers/{code}` | Ficha con todo el recorrido |
| `GET /admin/teachers/{code}/contacts` | Contactos de la ficha |
| `POST /admin/validations/{progressId}` | Validar, rechazar con nota y deshacer |
| `POST /admin/teachers/{code}/extra-tasks` | Añadir una tarea extra |
