# Contrato de la API · vista de profe y ciclo de validación

> Contrato de los endpoints de la #13 para que frontend (#40, #41) y API avancen en paralelo.
> La referencia viva, con los esquemas exactos, es `http://localhost:8000/docs` (OpenAPI que genera FastAPI).
> Los endpoints de configuración del recorrido (`/admin/countries`, `/admin/programs`, `/admin/versions`…) son de la #42 y están en esa issue.

## Convenciones

- **Rutas en inglés y JSON en camelCase** (`teacherCode`, `progressStatus`). Los valores de estado se dejan en español, igual que en la BBDD: `completada`, `validada`, `rechazada`, `activa`, `trabajando`…
- **La profe se identifica por `profesor.codigo`** (`PN-` + 6 caracteres, p. ej. `PN-7K3QX9`), nunca por el id ni por el nombre.
- **Errores** con el formato acordado en la #42: `{"detail": [{"code": "...", "message": "..."}]}`, con el mensaje en español listo para mostrar.
  - `404`: no existe (`teacher_not_found`, `task_not_found`, `progress_not_found`).
  - `409`: va contra una regla de negocio (`case_closed`, `task_already_validated`, `task_not_validatable`, `invalid_transition`).
  - `422`: el cuerpo no tiene el formato correcto (formato estándar de FastAPI). Por ejemplo, rechazar sin nota.
  - `503`: la BBDD no responde (`database_unavailable`).
- **Sin login hasta el 20/01**: las validaciones se guardan a nombre del usuario staff de demo (`usuario.id = 1`).

## Endpoints

| Método y ruta | Qué hace | Respuesta |
|---|---|---|
| `GET /teachers/{code}/journey` | Recorrido de la profe | `Journey` |
| `PUT /teachers/{code}/tasks/{taskId}` | Marca (`{"isCompleted": true}`) o desmarca (`false`) una tarea | `Journey` actualizado |
| `GET /admin/validations?program=&phaseId=` | Cola de tareas pendientes de validar; los dos filtros son opcionales | `PendingValidation[]` |
| `POST /admin/validations/{progressId}` | `{"decision": "validada"}`, `{"decision": "rechazada", "note": "..."}` o `{"decision": "completada"}` para deshacer | `ReviewResult` |
| `GET /health` | La API responde y llega a la BBDD | `{"status": "ok"}` |

### `Journey` (ejemplo resumido)

```json
{
  "teacherCode": "PN-CUK7ZG",
  "program": "Secundaria",
  "status": "activa",
  "progressPercent": 12,
  "daysInCurrentPhase": 37,
  "pace": "on_track",
  "currentPhaseId": 13,
  "phases": [
    {
      "id": 13, "name": "Papeles", "order": 1, "isArchived": false,
      "state": "current", "startedAt": "2026-11-19", "completedAt": null,
      "tasks": [
        {
          "id": 61, "name": "Título y notas", "description": "…", "order": 2,
          "isRequired": true, "isMilestone": false, "requiresValidation": true,
          "isFinal": false, "isExtra": false, "isArchived": false,
          "progressId": 812, "progressStatus": "validada", "completedAt": "2026-11-30", "note": null, "pace": null,
          "materials": [{ "type": "pdf", "title": "…", "url": "https://…" }]
        }
      ]
    }
  ]
}
```

- `state` de cada fase: `done`, `current` (como mucho una), `next` o `archived`.
- `startedAt` y `completedAt` de cada fase, y `completedAt` de cada tarea (el día que la marcó), dan la línea temporal tipo seguimiento de envío (#40).
- `progressStatus`: `null` (sin marcar), `completada` (marcada; si `requiresValidation`, pendiente del equipo), `validada` o `rechazada` (con `note`).
- `pace` (semáforo, ADR-012): `on_track` (Normal), `slow` (Más lento), `stalled` (Parado) o `null`.
  - En una **tarea**, solo lo llevan las pendientes de la fase actual. Es `null` si menos de 20 profes la han hecho.
  - En el **recorrido**, es el de su peor tarea pendiente. Es `null` si ninguna tiene color o si el caso no está `activa`.
  - Para «Tarea lenta: …» en la vista del equipo (#41), usa el nombre de la tarea con peor `pace`.

### `PendingValidation`

```json
{ "progressId": 812, "teacherCode": "PN-CUK7ZG", "program": "Secundaria",
  "phaseName": "Papeles", "taskName": "Título y notas", "submittedOn": "2026-12-20" }
```

No lleva datos personales: el nombre de la profe no sale de la API.

### `ReviewResult`

```json
{ "progressId": 812, "progressStatus": "validada", "teacherCode": "PN-CUK7ZG", "teacherStatus": "activa" }
```

`teacherStatus` cambia a `trabajando` al validar la tarea final.

## Reglas de negocio

Viven en `src/backend/app/journey.py` (recorrido), `src/backend/app/pace.py` (semáforo) y `src/backend/app/admin.py` (validación), cada una en un solo sitio y con test.

1. **El recorrido sale de la versión del caso** (`profesor.programa_version_id`, ADR-010). Incluye las tareas extraordinarias de esa profe y no las de otras.
2. **Lo archivado no se ve, salvo que la profe ya lo hubiera hecho.** En ese caso aparece con `isArchived: true` («ya no es necesaria»).
3. **Fase actual**: la primera fase no archivada con alguna tarea pendiente. Solo cuentan las tareas **obligatorias, no extraordinarias y no archivadas**, así que una extraordinaria nunca hace retroceder a la profe.
4. **Una tarea `completada` cuenta ya como hecha para la fase actual, sin esperar a la validación.** Así queda resuelta la decisión abierta de la #13: la profe avanza aunque el equipo tarde en validar.
   - Excepción: **la tarea final solo cuenta cuando está `validada`** (ADR-005), porque nadie está trabajando hasta que el equipo lo confirma.
5. **Fechas.** Una fase empieza el día que se completó la anterior (la fecha más reciente de sus tareas) o, si es la primera, el día de inicio del caso. `daysInCurrentPhase` cuenta desde ese día y nunca es negativo.
6. **Avance**: el porcentaje de tareas obligatorias del recorrido que ya están hechas (mismas tareas que en la regla 3).
7. **Marcar y desmarcar**:
   - Solo en casos abiertos (`activa` o `pausada`).
   - Marcar una tarea `rechazada` la reenvía: vuelve a `completada`, sin nota.
   - No se puede desmarcar una tarea `validada`.
8. **Validar o rechazar**:
   - Solo tareas con `requiresValidation` que estén `completada`.
   - Rechazar exige nota.
   - `completada` deshace una revisión.
   - Validar la tarea final pasa el caso a `trabajando`, y deshacerlo lo devuelve a `activa`.
