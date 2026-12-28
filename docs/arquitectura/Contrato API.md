# Contrato de la API · vista de profe, vista del equipo y ciclo de validación

> Contrato de los endpoints de la #13 para que frontend (#40, #41) y API avancen en paralelo.
> La referencia viva, con los esquemas exactos, es `http://localhost:8000/docs` (OpenAPI que genera FastAPI).
> Los endpoints de configuración del recorrido (`/admin/countries`, `/admin/programs`, `/admin/versions`…) son de la #42 y están en esa issue.

## Convenciones

- **Rutas en inglés y JSON en camelCase** (`teacherCode`, `progressStatus`). Los valores de estado se dejan en español, igual que en la BBDD: `completada`, `validada`, `rechazada`, `activa`, `trabajando`…
- **La profe se identifica por `profesor.codigo`** (`PN-` + 6 caracteres sin 0, O, 1 ni I, p. ej. `PN-7K3QX9`), nunca por el id ni por el nombre. Un código con otro formato da `422`.
- **El programa se identifica por su id (`programId`)**, nunca por el nombre: «Primaria» puede existir en varios países. Las respuestas traen también `country` (código del país, p. ej. `IE`); el recorrido de la profe trae además `countryName` (nombre para mostrar, p. ej. «Irlanda»).
- **Errores** con el formato acordado en la #42: `{"detail": [{"code": "...", "message": "..."}]}`, con el mensaje en español listo para mostrar.
  - `404`: no existe (`teacher_not_found`, `task_not_found`, `progress_not_found`, `news_not_found`).
  - `409`: va contra una regla de negocio (`case_closed`, `task_already_validated`, `task_not_validatable`, `task_archived`, `invalid_transition`, `another_open_case`, `contact_in_future`).
  - `422`: la entrada no tiene el formato correcto (formato estándar de FastAPI). Por ejemplo, rechazar sin nota, o un id menor que 1 o mayor que el máximo de un `integer` de PostgreSQL (2.147.483.647).
  - `503`: la BBDD no responde (`database_unavailable`).
- **Sin login hasta el 20/01**: las validaciones y los contactos se guardan a nombre del usuario staff de demo (`usuario.id = 1`).

## Endpoints

| Método y ruta | Qué hace | Respuesta |
|---|---|---|
| `GET /teachers/{code}/journey` | Recorrido de la profe | `Journey` |
| `PUT /teachers/{code}/tasks/{taskId}` | Marca (`{"isCompleted": true}`) o desmarca (`false`) una tarea | `Journey` actualizado |
| `GET /teachers/{code}/news` | Novedades sin leer de la profe, las más recientes primero. `?include=read` trae también las leídas | `News[]` |
| `POST /teachers/{code}/news/{newsId}/read` | La profe pulsa «Entendido». Repetirlo no cambia la fecha | `204` sin cuerpo |
| `GET /admin/overview?programId=` | Vista general del equipo: profes con el caso abierto, cuántas hay en cada fase y la cola de validación | `TeamOverview` |
| `GET /admin/teachers/{code}` | Ficha de una profe para el equipo | `TeacherFile` |
| `GET /admin/validations?programId=&phaseId=` | Cola de tareas pendientes de validar; los dos filtros son opcionales | `PendingValidation[]` |
| `POST /admin/validations/{progressId}` | `{"decision": "validada"}`, `{"decision": "rechazada", "note": "..."}` o `{"decision": "completada"}` para deshacer | `ReviewResult` |
| `GET /admin/teachers/{code}/contacts` | Contactos del equipo con la profe y el último (#38) | `TeacherContacts` |
| `POST /admin/teachers/{code}/contacts` | Registra un contacto a mano: `{"date": "2026-12-20", "channel": "llamada", "note": "..."}`; `note` es opcional | `201` con `TeacherContacts` actualizado |
| `GET /health` | La API responde y llega a la BBDD | `{"status": "ok"}` |

### `Journey` (ejemplo resumido)

```json
{
  "teacherCode": "PN-CUK7ZG",
  "programId": 3,
  "program": "Secundaria",
  "country": "IE",
  "countryName": "Irlanda",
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
  - En una tarea `rechazada` no cuentan los días que esperó la revisión, así que su color puede ser mejor de lo que sugiere `daysInCurrentPhase`, que sí cuenta todos los días de la fase.
  - En el **recorrido**, es el de su peor tarea pendiente. Es `null` si ninguna tiene color o si el caso no está `activa`.

### `News`

```json
{ "id": 7, "type": "archivo", "message": "La tarea «C1 oficial» ya no es necesaria. Motivo: …",
  "phaseName": null, "taskName": "C1 oficial", "createdAt": "2026-12-27T10:00:00Z", "readAt": null }
```

- `type`: `alta` (algo vuelve al recorrido o hay un material nuevo), `archivo` (algo ya no es necesario) o `extraordinaria`.
- `phaseName` y `taskName`: de qué habla. Siempre viene uno de los dos.
- `readAt`: `null` si no la ha leído. Las leídas se conservan.

### `PendingValidation`

```json
{ "progressId": 812, "teacherCode": "PN-CUK7ZG", "programId": 3, "program": "Secundaria", "country": "IE",
  "phaseName": "Papeles", "taskName": "Título y notas", "submittedAt": "2026-12-20" }
```

No lleva datos personales: el nombre de la profe no sale de la API.

### `TeamOverview` (ejemplo resumido)

```json
{
  "counts": { "on_track": 61, "slow": 13, "stalled": 45 },
  "teachers": [
    { "teacherCode": "PN-24CV6S", "programId": 2, "program": "Primaria", "country": "IE", "status": "activa",
      "phaseId": 7, "phaseName": "Papeles", "phaseOrder": 1,
      "daysInPhase": 103, "progressPercent": 7,
      "pace": "stalled", "slowTaskName": "Título y notas" }
  ],
  "distribution": [
    { "programId": 2, "program": "Primaria", "country": "IE", "order": 1, "phaseName": "Papeles", "teachers": 28,
      "counts": { "on_track": 7, "slow": 4, "stalled": 15 } }
  ],
  "pendingValidations": [ /* PendingValidation[], como GET /admin/validations */ ]
}
```

- `teachers`: una fila por caso abierto (`activa` o `pausada`). La fase actual sale de las mismas reglas que el recorrido de la profe.
- `distribution`: cuántas profes hay en cada fase de cada programa, incluidas las fases vacías. Las fases son las de la versión publicada de cada programa y se agrupa por la **posición** de la fase, así que una profe que sigue una versión anterior cuenta en la fase que ocupa esa posición.
- `counts` (total y por fase): profes por color del semáforo. Las que no tienen color (`pace: null`) no se cuentan, así que la suma puede ser menor que `teachers`.
- `slowTaskName`: la tarea que frena a la profe (la primera con el peor color) si `pace` es `slow` o `stalled`; si no, `null`. Es la alerta «Tarea lenta: …» de la vista del equipo (#41).
- **El contrato manda:** los recuentos van anidados en `counts` (también en cada fila de `distribution`), y el frontend (#41, PR #43) se adapta a esta forma.
- **Sin datos personales**: ni nombre ni email. Hasta que haya login (20/01), la API no expone datos que identifiquen a nadie.

### `TeacherFile`

Lo mismo que `Journey`, más:

```json
{ "startedAt": "2026-09-01", "statusSince": "2026-09-01", "slowTaskName": "Título y notas" }
```

`startedAt` es el día en que empezó el caso, y `statusSince` desde cuándo está en su estado actual (`activa`, `pausada`…). `slowTaskName` es la misma alerta que en la vista general. Los contactos (#38) van aparte, en `GET /admin/teachers/{code}/contacts`.

### `ReviewResult`

```json
{ "progressId": 812, "progressStatus": "validada", "teacherCode": "PN-CUK7ZG", "teacherStatus": "activa" }
```

`teacherStatus` cambia a `trabajando` al validar la tarea final.

### `TeacherContacts`

```json
{
  "teacherCode": "PN-CUK7ZG",
  "lastContact": { "id": 31, "date": "2026-12-20", "channel": "llamada", "note": "Resuelta una duda sobre los papeles", "by": "Staff Demo 1", "source": "manual" },
  "contacts": [
    { "id": 12, "date": "2026-12-02", "channel": "whatsapp", "note": null, "by": null, "source": "crm" },
    { "id": 31, "date": "2026-12-20", "channel": "llamada", "note": "Resuelta una duda sobre los papeles", "by": "Staff Demo 1", "source": "manual" }
  ]
}
```

- `contacts` va del más antiguo al más reciente; `lastContact` es el último, o `null` si no hay ninguno.
- `channel`: `llamada`, `whatsapp` o `email`. `source`: `manual` o `crm`.
- `note` y `by` pueden ser `null`: la nota es opcional y el CRM no dice con seguridad quién escribió.
- La fecha no puede ser futura (`409`) y la nota admite 200 caracteres como máximo (`422`). Nunca se guarda la conversación (ADR-009).
- **Es información interna del equipo**: la vista de la profe no debe enseñar `note`.

## Reglas de negocio

Viven en `src/backend/app/journey.py` (recorrido), `src/backend/app/pace.py` (semáforo) y `src/backend/app/admin.py` (validación), cada una en un solo sitio y con test.

1. **El recorrido sale de la versión del caso** (`profesor.programa_version_id`, ADR-010). Incluye las tareas extraordinarias de esa profe y no las de otras.
2. **Lo archivado no se ve, salvo que la profe ya lo hubiera hecho.** En ese caso aparece con `isArchived: true` («ya no es necesaria»).
   - Una tarea rechazada no cuenta como hecha. Una fase que se queda sin nada que enseñar no sale.
   - Si algo obligatorio archivado se recupera y la profe ya había pasado de esa fase, le llega como tarea extraordinaria (`isExtra: true`) y la original no se le muestra.
   - Quien ya está `trabajando` solo ve lo que hizo: ni algo recuperado ni otra tarea final reabren su recorrido.
3. **Fase actual**: la primera fase no archivada con alguna tarea pendiente. Solo cuentan las tareas **obligatorias, no extraordinarias y no archivadas**, así que una extraordinaria nunca hace retroceder a la profe.
4. **Una tarea `completada` cuenta ya como hecha para la fase actual, sin esperar a la validación.** Así queda resuelta la decisión abierta de la #13: la profe avanza aunque el equipo tarde en validar.
   - Excepción: **la tarea final solo cuenta cuando está `validada`** (ADR-005), porque nadie está trabajando hasta que el equipo lo confirma.
5. **Fechas.** Una fase empieza el día que se completó la anterior (la fecha más reciente de sus tareas) o, si es la primera, el día de inicio del caso. Si lo que la frenaba se archivó, la fase siguiente empieza el día en que se archivó; lo archivado antes de que ella llegara no cambia nada. `daysInCurrentPhase` cuenta desde ese día y nunca es negativo.
6. **Avance**: el porcentaje de tareas obligatorias del recorrido que ya están hechas (mismas tareas que en la regla 3).
7. **Marcar y desmarcar**:
   - Solo en casos abiertos (`activa` o `pausada`).
   - Marcar una tarea `rechazada` la reenvía: vuelve a `completada`, sin nota.
   - No se puede desmarcar una tarea `validada`.
8. **Validar o rechazar**:
   - Solo tareas con `requiresValidation` que estén `completada`.
   - Rechazar exige nota.
   - Una tarea archivada, o de una fase archivada, ya no se revisa (`409 task_archived`) y sale de la cola.
   - `completada` deshace una revisión.
   - Validar la tarea final pasa el caso a `trabajando`, y deshacerlo lo devuelve a `activa`.
   - **Limitación conocida:** deshacer siempre lo devuelve a `activa`, aunque antes estuviera `pausada`, porque la BBDD no guarda el estado anterior. Es un caso raro (validar por error la final de una profe en pausa) y hoy las pausas no se pueden poner desde la API. Se arreglará guardando el estado anterior cuando exista la gestión de pausas.
   - No se puede deshacer si la profe ya tiene otro caso abierto en otro programa (`409 another_open_case`): solo puede tener un caso abierto a la vez.
