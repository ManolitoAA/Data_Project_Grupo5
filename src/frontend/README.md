# Frontend · Profes Nómadas (mock del MVP)

React + Vite (ADR-007). Mock navegable de la pantalla de la profe (#5) y del panel del equipo (#6).

## Arrancar

```bash
cd src/frontend
npm install
npm run dev        # http://localhost:5173
npm run build      # genera dist/
npm test           # reglas de la vista del equipo (node --test, sin dependencias)
```

## Pantallas

| URL | Qué enseña |
|---|---|
| `/?codigo=P-001` (por defecto) | Primaria, al día. La fase «Llegada a Irlanda» no tiene tareas. |
| `/?codigo=P-002` | Crèche, parada 52 días en «Búsqueda». |
| `/?codigo=P-003` | Secundaria, con «Registro aprobado» rechazada y su nota. |
| `/?codigo=P-004` | Primaria, ya trabajando en Irlanda. |
| `/?codigo=P-999` | Código inexistente. |
| `/?vista=admin` | Vista del equipo (#41): «Profes» (pendientes de validar, lista y ficha) y «Resumen» (semáforo por fase, sin datos personales). |

## Datos

Todo el acceso a datos pasa por `src/api.js`. Con `VITE_API_URL` vacío (ver `.env.example` en la raíz del repo) usa los mocks en memoria de `src/mocks/`; con una URL, llama a la API con `fetch`. Las pantallas no cambian. Los cambios en modo mock se pierden al recargar.

Los datos de la vista del equipo (`src/mocks/team.json`) son una copia de `db/seed.sql` a 22/12/2026. Las tareas pendientes, rechazadas y lentas y los contactos están inventados, porque el seed todavía no los tiene. `src/mocks/team.js` hace de API: calcula la fase actual y el semáforo (ADR-008) hasta que lo haga el backend.

### Endpoints que usa la vista del equipo (propuesta para la #13)

| Endpoint | Qué devuelve o recibe |
|---|---|
| `GET /admin/overview` | `programs` (fases con `normalDays`), `teachers` (profes activas) y `pendingValidations` |
| `GET /admin/teachers/{code}` | Ficha: datos, `contacts` (#38), `slowTaskName` (#39) y `phases` con sus tareas y fechas |
| `POST /admin/validations/{progressId}` | `{ decision, note }`. `decision`: `validada`, `rechazada` (con nota) o `completada` (deshace una validación) |
| `POST /admin/teachers/{code}/extra-tasks` | `{ name, message }` (#42) |

`pace` es `on_track`, `slow`, `stalled` o `null` cuando la fase no tiene histórico suficiente. La forma exacta de cada respuesta está en `src/mocks/team.js`.
